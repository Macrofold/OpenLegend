# inZOI — Game Research Dossier (G207)

[Library](../README.md) · [Roster](../research-roster.md) · [Requirements](../research-requirements.md) · [Run ledger](../research-progress-openlegend-adjacent-2026-12-25.md)

---

## 1. Identity, versions, and scope (R01)

- **Title:** *inZOI* (Steam App ID `2456740`) `[S01][S03]`
- **Developer:** **inZOI Studio** (spun off as an independent creative subsidiary of Krafton in December 2024; scaled from ~50 to ~140 staff) `[S01][S02]`
- **Publisher:** **KRAFTON, Inc.** (South Korea) `[S01][S04]`
- **Game Director / Producer / Studio CEO:** **Hyungjun "Kjun" Kim** (20+ year South Korean MMO veteran, previously *Aion* and *Elyon*) `[S01][S02]`
- **Engine:** **Unreal Engine 5** (Nanite + Lumen; upgraded to **Unreal Engine 5.6** in v0.8.0 in April 2026) `[S01][S13][S25]`
- **Pricing & Early Access Policy:** **$39.99 USD** base Early Access price; Krafton and Kjun committed that **all DLCs and expansions released during Early Access are 100% free** and permanently retained by Early Access buyers after 1.0 `[S04][S05]`.
- **Complete 2023–Late 2026 Release & Update Arc:**
  - **November 2023 (G-STAR):** Officially unveiled in Busan `[S01]`.
  - **August 21–26, 2024 (*Character Studio* Demo):** 5-day Steam demo peaking at **18,657 concurrent players**, seeding **Canvas** UGC ahead of launch `[S06]`.
  - **January 2025 (CES 2025):** Krafton & NVIDIA unveil **Smart Zoi** ("Co-Playable Character" / CPC) powered by NVIDIA ACE `[S07]`.
  - **March 20–27, 2025 (*Creative Studio* Demo) & March 25–26 Denuvo Reversal:** Second demo peaked at **11,924 CCU**; players discovered undisclosed Denuvo DRM, and Kjun permanently **removed Denuvo within 48 hours** ahead of launch to support modding `[S06][S08]`.
  - **March 28, 2025 (Steam Early Access Launch — v0.1.x):** Hit #1 Steam Global Top Sellers in 40 minutes, peaked at **87,377 concurrent players**, and sold **1 million copies within 1 week** (April 4, 2025) `[S03][S04]`.
  - **June 13, 2025 (v0.2.0 & ModKit Launch):** Free **inZOI ModKit** launched via Epic Games Store with CurseForge integration; added adjustable gender identity/romantic attraction settings `[S09]`.
  - **August 20, 2025 (v0.3.0, Free *Island Getaway* DLC, & macOS Launch):** Added 3rd city **Cahaya** (tropical archipelago), swimming/snorkeling, farming, mining, scooters, crushes/divorces, and native **Apple Silicon (M2+) macOS** release on Steam & Mac App Store `[S10]`.
  - **October 2025 (v0.4.0):** 3-day playable ghosts, cemeteries, funeral homes, and Halloween systems `[S11]`.
  - **December 2025 (v0.5.0):** Player-run businesses, crime & jail, expanded family trees, multitasking `[S11]`.
  - **2026 "Fundamentals First" Pivot:** v0.6.0 (Feb 2026, Canvas filters & Smart Zoi tuning), v0.7.0 (Mar 2026 1st Anniversary — SSGI visuals, active flower shops/theaters, **hot-loading mods**), v0.8.0 (Apr 2026 — **UE5.6**, Simulation Presets & Performance Safeguard, 10+ careers), v0.9.0 (Jun 2026 — Active High School across 3 cities), v0.10.0 (Sep 2026 — cross-city vacations, dine-in restaurants, **Smart Zoi contextual decision overhaul + UI icons**), v0.11.0 (Oct 2026 — **native Lua script modding** + MCP AI scripting support), and **v0.12.0 + Free *inZOI: Spotlight* DLC (December 2, 2026 + hotfixes v0.12.1–v0.12.3)** adding 4th city **Evermont** (celebrity/acting/idol stardom), curved walls, mid-save mod toggling (for non-graphic/non-audio script and data mods), memory logs, Mac mod support, and an **$8,000 Script Mod Starter Sprint** `[S12][S13][S14][S15]`.
- **Platform & 1.0 Status (Late December 2026):** Still in **PC & macOS Early Access (v0.12.x)**; **PlayStation 5** is officially confirmed to launch alongside **PC Version 1.0 in H1 2027** (pivoting away from an Early Access console port), while **Xbox Series X|S** remains *"under consideration"* `[S15][S16]`. Two experimental 2026 R&D tracks—**Canvastown** (compact Build-Mode multiplayer neighborhood) and **Fate Engine** (replayable/shareable emergent life-run generator)—are also in development `[S16]`.

---

## 2. Core mechanics and design absences (R02)

*inZOI* is the first big-budget Unreal Engine 5 open-world life simulator built to challenge *The Sims* directly—and the **highest-profile commercial test of on-device Small Language Model (SLM) autonomous NPCs** in live release `[S01][S07][S22]`.

### Core Systems
1. **Needs, Traits, Urges, Values & Life Stages:**
   - **Eight Core Needs:** **Hunger, Hygiene, Bathroom, Sleep, Energy** (separate from Sleep), **Fun, Social**, and **Recognition** (need for social validation; critically low Recognition drives sadness) `[S01][S17]`.
   - **18 Enneagram-Inspired Personality Traits** (9×2 pairings: *Perfectionist/Social Activist, Volunteer/Charmer, Socialite/Go-Getter, Visionary/Individualist, Scholar/Explorer, Collaborator/Sentinel, Entertainer/Adventurer, Leader/Authoritarian, Mediator/Dreamer*) plus up to 2 supplemental temperaments (*Bookworm, Clumsy, Workaholic*, etc.) `[S17]`.
   - **Urges & Values:** Dynamic short-term **Urges** yield reward coins; post-puberty **Values** (Accomplishment, Authority, Coexistence, Safety, Autonomy, Love, Pleasure, etc.) cross a **60-point worldview threshold** unlocking unique dialogue/interactions `[S17]`.
   - **Nine Life Stages:** Newborn (~1 day) → Toddler → Child → Adolescent → Teenager → Young Adult → Adult → Middle Age → Senior, with family trees, active high school (v0.9.0), crushes, marriages, divorces, and **3-day playable ghosts** post-death (v0.4.0) `[S10][S11][S13][S17]`.
2. **Karma, Crime & City-Level God Controls:**
   - Actions register as **Blue (good) or Red (bad) Karma**, aggregating into a **City Karma Report**; players can intervene in low-karma citizens, commit crimes/serve jail time (v0.5.0+), or trigger bad-karma ghost outcomes `[S11][S18]`.
   - **City Edit (*Manage City*):** Built-in god sliders tune weather, temperature, **digital billboards** (custom images or YouTube links), **city cleanliness/pollution** (down to littered streets and withering trees), stray cat/dog/wildlife density, civic consciousness, and accident rates without requiring mods `[S18]`.
3. **Careers, Active Workplaces & Four Open Cities:**
   - Accessible via smartphone **Career App** interviews, spanning **Active Careers** (Firefighter, Idol, Amusement Park Staff, Furniture Store, Player-Run Businesses like flower shops/theaters, Acting/Stardom in Evermont) and **Rabbit-Hole Careers** (Attorney, Developer, Reporter, Professor, Office Worker, Gangster, plus 10+ freelance/regular jobs in v0.8.0) `[S11][S12][S13][S15][S19]`.
   - Four distinct cities as of December 2026: **Dowon** (Seoul-inspired urban hub), **Bliss Bay** (Southern California coast), **Cahaya** (Southeast Asian archipelago), and **Evermont** (entertainment/stardom metropolis) `[S10][S15][S19]`.
4. **Create-a-Zoi, Build Mode & Generative/Capture Tools:**
   - 250+ customization points, freeform room/lot architecture (with curved walls in v0.12.0), plus built-in **AI 3D Printer** (single 2D photo → 3D in-game prop), **on-device AI Texture Generator** (text prompt → seamless fabric/wallpaper), **Video-to-Motion** (extracting custom dances/animations from video clips), and **iPhone Live Link Face** live facial capture `[S06][S15][S20]`.
5. **Smart Zoi (NVIDIA ACE On-Device SLM Autonomy):** Detailed fully in §6 below—uses a distilled **0.5B Mistral-NeMo-Minitron** local SLM driven by natural-language prompts ("Zoi Pen"), live inner-thought bubbles, and nightly sleep-diary reflections that reshape next-day schedules `[S07][S22][S23]`.

### Explicit Design Absences
- **No combat, survival-wilderness crafting progression, or traditional RPG quest narrative:** Strictly a domestic/urban social life simulator (though farming, mining, and fishing arrived in Cahaya v0.3.0) `[S10]`.
- **No real-time player-to-player multiplayer yet:** Single-player only through December 2026 (*Canvastown* multiplayer R&D remains experimental) `[S16]`.
- **No deep emergent conversational text chat between player and Zois:** Unlike *Where Winds Meet* (G213), Zois speak fictional gibberish rather than holding open-ended typed dialogues with the player; Smart Zoi generates *inner monologues and action decisions*, not live back-and-forth natural-language dialogue `[S23][S26]`.

---

## 3. Items, entities, and systemic composition (R03)

| System Layer | Representative Entities & Items | Systemic Coupling |
| --- | --- | --- |
| **Zoi Cognitive Stack** | 8 Needs, 18 Personality Traits, 2 Temperaments, Urges, 60-pt Values, Ambitions, Karma, **Smart Zoi 0.5B SLM** ("Zoi Pen" + Nightly Diary) `[S17][S23]` | Combines classical utility-AI life simulation with an experimental on-device language model layer—exposing severe arbitration conflicts when SLM prompts override survival needs `[S24]`. |
| **Creation & UGC Stack** | 250+ CAZ sliders, **AI 3D Printer**, **AI Texture Generator**, Video-to-Motion, iPhone Live Link, Build Mode, **Canvas** hub, **ModKit + Lua + CurseForge** `[S06][S14][S20][S21]` | Turns ordinary players into prolific asset creators (470K Canvas uploads on Day 1) while pushing photorealism and generative AI directly into everyday play `[S04][S20]`. |
| **Cities & Economy** | **Meow (`ℳ`)** primary currency (plus **Meow Coins** / Purr Coins & Resort Coins), 4 Cities (Dowon, Bliss Bay, Cahaya, Evermont), Player-Run Businesses, High Schools, Cemeteries, **City Edit** sliders `[S11][S13][S15][S18][S19]` | Offers enormous surface breadth—at the risk of early-access "wide puddle, shallow simulation" criticism before 2026's *Fundamentals First* deepening `[S12][S30][S32]`. |

---

## 4. Fictional economy, progression, time, and loss (R04)

- **Domestic Financial Loop:** Households earn **Meow (`ℳ`)** through careers, freelancing, active businesses (flower shops, theaters, stardom gigs), farming/gem crafting in Cahaya, or creative hobbies, spending income on rent/real estate, furnishings, vacations, and lifestyles—supplemented by separate reward currencies (**Meow Coins** / Purr Coins for Urges/Ambitions and Resort Coins) `[S10][S12][S15][S19]`.
- **Separation from Real-Money Monetization:** Despite their `"Coins"` naming, **Meow (`ℳ`), Meow Coins / Purr Coins, and Resort Coins** are purely earned in-world gameplay currencies with **zero real-money microtransaction shop**; *inZOI*'s business model is strictly **$39.99 USD** buy-to-play Early Access with all Early Access DLCs (*Island Getaway*, *Spotlight*) free to claim during Early Access and permanently retained after 1.0 `[S04][S05][S10][S15]`.
- **Soft Progression & Low Loss:** Progression is intrinsic and generational—climbing career ladders, earning awards in Evermont, steering family trees across nine life stages, shaping City Karma, or chasing Ambitions `[S15][S17]`. Loss occurs through poverty/neglect, incarceration (v0.5.0), relationship breakups/divorces, accidental death (including early viral car-accident bugs patched post-launch), or bad-karma haunting—softened by playable 3-day ghosts and player-controlled cheat/City Edit tools `[S11][S18][S27][S39]`.
- **Retention Reality:** Like most pure sandbox life sims without an external survival threat or deep interconnected social drama, *inZOI* showed classic **"dollhouse completion" drop-off**—players spent 10–20 hours building dream characters and apartments, hit shallow daily routines, and left until major free DLC drops (*Cahaya*, *Spotlight*) pulled them back `[S29][S30][S32]`.

---

## 5. Worked cross-system gameplay situations (R05)

*All six situations below are constructed from verified systems documentation, Smart Zoi technical reports, and player/critic feedback; they are not firsthand play logs.*

### Situation 1: Smart Zoi "Zoi Pen" Prompt Shaping Daily Autonomy & Nightly Diary
- **Intention:** Guide a Zoi's emergent personality without micro-clicking every interaction `[S23]`.
- **Conditions:** PC equipped with an NVIDIA RTX 4070 Super (12 GB VRAM); Smart Zoi enabled (`Minitron 0.5b Smartzoi`, ~1 GB VRAM); v0.10.0+ contextual icons active `[S13][S22][S23]`.
- **Actions:** Player types a ~20-word prompt into the Zoi Pen: *"A frugal aspiring chef who secretly feels guilty passing hungry strangers and dreams of opening a neighborhood cafe"* `[S23]`.
- **Interaction:** During the day, thought bubbles surface the 0.5B SLM's reasoning—choosing a modest snack before dinner plans and buying street food for a struggling townie; when the Zoi sleeps, Smart Zoi writes a nightly diary reflection reinforcing cooking and generosity priorities for the next morning's autonomous schedule `[S07][S23]`.
- **Result:** Produces compelling, readable moments of narrative personality that feel genuinely authored by the character `[S23]`.
- **Next decision:** Open an active business lot to align mechanical progression with the Zoi's evolving diary `[S11][S12]`.

### Situation 2: Zero-Modeling Furniture & Fashion Pipeline via AI 3D Printer + Canvas
- **Intention:** Furnish a Dowon loft with an heirloom teapot and custom fabric sofa matching a real-world photo `[S20]`.
- **Conditions:** Player has zero Blender experience; base game provides on-device Text-to-Image texture synthesis and photo-to-3D object printing `[S20]`.
- **Actions:** Player uploads a smartphone photo of a ceramic teapot to the **AI 3D Printer**, types a prompt into the **AI Texture Generator** for woven indigo linen, places both inside Build Mode, and publishes the finished room to **Canvas** `[S20][S21]`.
- **Interaction:** Other players browse Canvas (filtered by address, traits, and mods since v0.6.0) and one-click download the furnished apartment straight into their own city `[S12][S21]`.
- **Result:** Dramatically compresses asset creation from hours of 3D modeling into minutes—fueling 470,000+ Canvas uploads on Day 1 `[S04]`.
- **Next decision:** Note the ethics trade-off: despite Krafton disclosing training strictly on ~20M CC images and ~46,000 owned/licensed 3D meshes, some players refuse AI-tagged assets `[S20]`.

### Situation 3: City Karma Spiral & Active Civic Intervention
- **Intention:** Transform sleek Dowon into a grimy noir neighborhood full of petty crime and bad-karma ghosts `[S11][S18]`.
- **Conditions:** Player opens **Manage City / City Edit** sliders alongside v0.4.0 afterlife and v0.5.0 crime updates `[S11][S18]`.
- **Actions:** Player dials down City Cleanliness (spawning littered streets and withering trees), raises stray animal density, uploads moody custom billboard videos, and nudges Zois toward Red Karma thefts and arguments `[S18]`.
- **Interaction:** City Karma deteriorates visibly; offending Zois land in jail, while dying bad-karma Zois return as 3-day playable ghosts haunting local cemeteries `[S11][S18]`.
- **Result:** Gives sandbox storytellers sweeping environmental mood control natively inside the UI `[S18]`.
- **Next decision:** Switch to a virtuous "Social Activist" Zoi to intervene in low-karma citizens and restore civic balance `[S17][S18]`.

### Situation 4: Native Lua Script Modding + Hot-Loading in v0.11.0–v0.12.0
- **Intention:** Build a custom neighborhood gossip and career-event mod without restarting the game on every test edit `[S12][S14]`.
- **Conditions:** Creator installs free **inZOI ModKit** (Epic Games Store) after Oct–Dec 2026 v0.11.0/v0.12.0 updates `[S09][S14][S15]`.
- **Actions:** Creator writes a native **Lua script** using the built-in Lua editor (optionally accelerated via MCP AI coding assistants like Claude Code/Codex), tests it live via **hot-loading**, toggles it mid-save, and publishes directly to the integrated **CurseForge** mod browser (also eligible for the Nov–Dec 2026 $8,000 *Script Mod Starter Sprint*) `[S12][S14][S15]`.
- **Interaction:** Steam and macOS players browse and install the mod in-game with zero manual DLL injection `[S14][S15]`.
- **Result:** Solves the classic *Sims* cycle of reverse-engineered script hacks and restart-heavy testing `[S14]`.
- **Next decision:** Monitor quarterly Early Access engine updates (like UE5.6 in v0.8.0) that still risk breaking scripts before 1.0 API freeze `[S13]`.

### Situation 5 (Failure / Counterexample): The Smart Zoi "Loop / Lobotomy" & Performance Cliff
- **Intention:** Enable Smart Zoi across a busy four-person household on a mid-range RTX 3060 / 4060 PC for richer emergent drama `[S22][S24]`.
- **Conditions:** Early 2025–2026 experimental Smart Zoi running `Minitron 0.5b` locally alongside UE5 Lumen GI and city crowd AI `[S22][S25]`.
- **Actions:** Player leaves household autonomy running for an in-game week `[S24]`.
- **Interaction:** FPS drops sharply with mid-range stutter/crashes; worse, Smart Zois repeatedly fall into compulsive **"lobotomy loops"**—ignoring flashing-red Hunger and Sleep needs to endlessly sweep streets, stare into mirrors, cook untouched plates, or read books nonstop despite hating books, while thought bubbles merely rationalize decisions the underlying utility AI already fired `[S24]`. Meanwhile, AMD Radeon, Intel Arc, and macOS owners cannot run Smart Zoi natively at all `[S22]`.
- **Result:** A large share of players disable Smart Zoi permanently, calling it a heavy gimmick—forcing Krafton's Feb–Sept 2026 loop tuning, Performance Safeguard auto-throttling, and v0.10.0 contextual overhaul `[S12][S13][S24]`.
- **Next decision:** Critical Open Legend lesson: never let an ungrounded LLM/SLM layer hijack hard survival/schedule invariants or act as cosmetic flavor text pasted over thin mechanics.

### Situation 6 (Limitation / Counterexample): The Launch "Pretty Dollhouse" & Photorealism Tone Paradox
- **Intention:** Play *inZOI* for 60 hours of hilarious, heartwarming multi-generational family chaos right at March 2025 Early Access launch `[S30][S32]`.
- **Conditions:** Early Access v0.1.x ships stunning UE5 character/build tools alongside thin day-to-day social reactivity and awkward conversations `[S30][S32][S34]`.
- **Actions:** Player spends 6 hours sculpting photorealistic Zois and a dream home, then hits Play to mingle in Dowon `[S32][S35]`.
- **Interaction:** Strangers feel hard to track organically, dialogue prompts feel sterile/corporate, and hyper-realistic UE5 faces clash against goofy life-sim gags—leading critics (*GameSpot* "Pretty Vacant", *PC Gamer* "all style, no substance", *RPS* "Soulless simulation") and players to bounce fast (Steam monthly average dropping **77% MoM** from ~9,416 in April to ~2,168 in May 2025, >95% off the 87k peak) `[S29][S31][S32][S34][S39]`.
- **Result:** Proves photorealism and feature checklists cannot substitute for emotionally legible, persistent social consequences—prompting Kjun's 2026 **"Fundamentals First"** pivot `[S12][S32]`.
- **Next decision:** Re-test in late 2026 (post-High School, Businesses, Vacations, Evermont, Memory Logs) or wait for H1 2027 Version 1.0 `[S13][S15][S16]`.

---

## 6. People, AI, social dynamics, and multiplayer topology (R06)

- **Smart Zoi — Exact Architecture & Lessons for Open Legend:**
  - Built jointly by Krafton and **NVIDIA** under **NVIDIA ACE** as a **Co-Playable Character (CPC)** running a heavily pruned, distilled **0.5-billion-parameter (500M) Mistral-NeMo-Minitron** Small Language Model **locally on-device** (`Minitron 0.5b Smartzoi`, consuming **~1 GB dedicated VRAM** on top of UE5 rendering) `[S07][S22]`.
  - *(Fact-check note: Although NVIDIA's broader Minitron line includes 2B, 4B, and 8B models used for games like *PUBG Ally* and *MIR5*, official NVIDIA ACE documentation and *PC Gamer* confirm *inZOI* uses the distilled **0.5B** model for real-time local latency alongside UE5 `[S07][S22]`.)*
  - **Hardware Lock-In:** Requires an **8 GB+ NVIDIA RTX GPU** (RTX 3060 min, RTX 4070 Super / 5070 12 GB recommended); relies on CUDA/Tensor Cores, leaving **AMD Radeon, Intel Arc, and macOS** users locked out `[S22]`.
  - **Cognitive Loop:** Player writes a free-form natural-language **"Zoi Pen"** prompt (~20 words recommended, 100 max) → 0.5B SLM blends traits/context into live **inner-thought bubbles** explaining actions → **nightly sleep reflection diary** updates next-day autonomous priorities `[S07][S23]`.
  - **Real-World Outcome (2025–2026):** Inspiring proof of concept undermined by FPS/stutter cost, compulsive **"lobotomy loops"** ignoring critical Hunger/Sleep, and **"superficial wrapper"** critiques when SLM prose merely rationalized baseline utility-AI picks `[S24]`. Krafton shipped major fixes across 2026—loop tuning (v0.6.0), UE5.6 + Performance Safeguard auto-throttling (v0.8.0), and v0.10.0's **contextual decision overhaul** with explicit UI icons marking Smart Zoi choices `[S12][S13]`.
- **Underlying Town & Social Simulation:** Beyond Smart Zoi, neighborhoods simulate dozens of background townies across open cities, upgraded through 2025–2026 with adjustable gender/romantic attraction, one-sided crushes, active high schools, crime/jail, businesses, local reputation, and memory logs `[S09][S10][S11][S13][S15]`. Strictly single-player through late 2026 while *Canvastown* multiplayer remains in R&D `[S16]`.

---

## 7. Art direction, audio, UI, and game feel (R07)

- **Unreal Engine 5 Visual Spectacle vs. Accessibility Wall:** Nanite geometry and Lumen global illumination deliver breathtaking contemporary Korean and Californian architecture and photorealistic fabrics—winning universal visual praise `[S25][S35][S36]`. Yet **Lumen GI** (cutting ~20%+ FPS on Ultra vs Medium), CPU crowd bottlenecks, UE5 traversal stutter, RAM leaks, and RTX 2060/3060+ minimums exclude huge swaths of *The Sims 4*'s casual laptop audience `[S22][S25]`.
- **Live-Mode UI Ergonomics & Photorealism Tone Paradox:** Director Kjun candidly admitted hyper-realism makes slapstick life-sim humor harder to pull off naturally, and critics noted character sliders can veer into uncanny proportions `[S32][S39]`. Meanwhile, live-mode UI packs clean minimalist smartphone apps, City Edit menus, and Build Mode palettes—yet critics (*IGN*, *PC Gamer*) found multi-layer social radial menus, dense notification feeds, and early lack of clear neighbor-tracking UI sluggish compared to CAZ and Build Mode's polish `[S30][S32]`.
- **Audio & Language:** Zois speak an original fictional gibberish language with floor-aware spatial audio occlusion `[S26]`. Soundtrack under **KRAFTON MUSIC** features **Ashley Alisha, K.Chozen (Kevin Cho), Keymaker, and Hyun** (theme *"Step Beyond"*) `[S26]`.

---

## 8. Lore, worldbuilding, and narrative structure (R08)

*(Minimal spoiler scope: inZOI is an open sandbox life simulator with no linear story campaign; this section covers its framing fiction, city identities, and Karma/Afterlife rules.)*

- **Corporate Meta-Simulation Framing:** Players act as newly hired interns at **AR Company** (*Augmented Reality Company*), managing simulated cities under their feline boss **Psycat** (a lilac bi-color Ragdoll cat who hosts *Psycat's Guide* for tips and cheats) `[S27]`.
- **Four Institutional City Identities:**
  - **Dowon** (Seoul-inspired dense East Asian metropolis): corporate office culture, street-food alleys, K-pop/idol entertainment, and tight urban apartments `[S19]`.
  - **Bliss Bay** (Southern California beachfront): boardwalk amusement parks, leisure tourism, suburban villas, and coastal casual careers `[S19]`.
  - **Cahaya** (v0.3.0 Southeast Asian tropical archipelago): self-sufficient island rhythms emphasizing farming, mining, fishing, gem-crafting, and resort living `[S10]`.
  - **Evermont** (v0.12.0 *Spotlight* entertainment capital): celebrity fame ecosystems, acting studios, award circuits, and high-visibility stardom culture `[S15]`.
- **Cosmic Karma & Reception Split:** All four cities sit beneath a quasi-mystical **Karma & Afterlife** layer where moral debts bind souls as 3-day playable ghosts haunting cemeteries `[S11][S18]`. Reception was split: some found Psycat endearing, whereas critics (*RPS*, *GamesRadar+*) felt the corporate gloss made the world feel sterile or *"dystopian consumerist"* `[S33][S34]`.

---

## 9. Production history, team, technology, and pivots (R09)

- **Rapid Corporate Spinoff & Scale:** Built inside Krafton under MMO veteran **Hyungjun "Kjun" Kim**, spun off as **inZOI Studio** in December 2024 and scaled from ~50 to **~140 employees** as a flagship non-*PUBG* franchise bet `[S02][S04]`.
- **Four Notable Leadership Pivots (2025–2026):**
  1. **Pre-Launch Denuvo Removal (<48 hours, Mar 2025):** Reversed silent DRM inclusion immediately after backlash, winning immense community goodwill `[S08]`.
  2. **2026 "Fundamentals First" Pivot:** After harsh launch critiques of surface-level breadth, Kjun refocused 2026 on core life simulation (high school, businesses, memory logs, optimization, UE5.6, Lua modding) before Version 1.0 `[S12][S13][S14]`.
  3. **Console Strategy Shift (Mid-2026):** Cancelled plans for an Early Access PS5 release, aligning **PS5 launch with PC Version 1.0 in H1 2027** while keeping Xbox Series X|S under evaluation `[S16]`.
  4. **Lower-Spec Social R&D (*Canvastown* & *Fate Engine*):** Exploring compact Build-Mode neighborhoods for multiplayer and structured replayable life-run stories `[S16]`.

---

## 10. Marketing, distribution, and virality (R10)

- **Masterclass in Competitive-Vacuum Timing:** Launched right after Paradox **cancelled *Life by You* (June 2024)** and amid peak *Sims 4* $1,000+ DLC fatigue, capturing uncontested AAA challenger buzz `[S06]`.
- **Two-Stage Viral Demo Funnel:** Limited-time *Character Studio* (Aug 2024, 18.7k CCU) and Twitch-Drops-seeded *Creative Studio* (Mar 2025, 11.9k CCU) turned TikTok/YouTube celebrity recreations into **#1 Most Wishlisted on Steam** ahead of *Hollow Knight: Silksong* and *Deadlock* `[S06]`.
- **Pro-Consumer Positioning:** "$39.99 + all Early Access DLC 100% free to claim during Early Access and permanently retained after 1.0" + instant Denuvo removal + candid Kjun Discord dev letters defused publisher skepticism and drove 1 million sales in seven days `[S04][S05][S08]`.

---

## 11. Commercial outcomes and economic analysis (R11 — Oct 13 Amendment)

### Commercial evidence record

| Field | Evidence and qualification |
| --- | --- |
| **Product and scope** | *inZOI* (inZOI Studio / KRAFTON, Inc.; Steam App ID `2456740`, Windows PC + Apple Silicon macOS via Steam & Mac App Store): **$39.99 USD** buy-to-play Early Access with **100% free Early Access DLCs** (*Island Getaway*, *Spotlight*). Strictly distinguished from parent Krafton's *PUBG*-dominated consolidated corporate revenue. `[S04][S05][S10][S15][S28]` |
| **Measurement period** | March 28, 2025 Early Access launch through December 25, 2026 (~21 months of Early Access telemetry; PC 1.0 & PS5 targeted H1 2027). `[S03][S16][S29]` |
| **Metric and currency** | Official 1-week sales milestone & Day-1 Canvas UGC count; audited Krafton consolidated corporate filings (KRW); observed Steam CCU (`2456740`); third-party Steam unit & unadjusted gross-revenue estimates (USD). Standalone *inZOI* revenue post-1M and Mac App Store units are undisclosed. `[S03][S04][S28][S29]` |
| **Reported results** | **1,000,000+ copies sold in 1 week** (by April 4, 2025 — Krafton's fastest-selling game to 1M; #1 Steam Global Top Sellers in 40 minutes) `[S04]`; **1.2M+ Canvas users & 470,000+ UGC uploads on Launch Day** `[S04]`; Steam CCU curve: **87,377 launch peak** (Mar 28, 2025) → Apr avg **~9,416** → May avg **~2,168** (-77% MoM) → 2025–2026 baseline **~2k–4k** punctuated by DLC spikes (**8,881** Aug 2025 *Cahaya*; **6,600+** Dec 2026 *Spotlight*) `[S03][S29]`; parent **Krafton consolidated** reported record **FY2025 revenue of KRW 3.3266T** (and Q1 2025 KRW 874.2B rev / KRW 457.3B op profit), crediting *inZOI* as a key new PC franchise contributor alongside core *PUBG* cash flows `[S28]`. |
| **Estimated revenue** | **Standalone *inZOI* Steam unadjusted gross revenue (Low / Base / High):** **$45M / $58M / $70M+ USD** across **1.3M / 1.55M / 1.85M+** estimated Steam copies (2025–2026) `[S29]`. **Mac App Store revenue:** **Not estimable.** *(Do not conflate parent Krafton's KRW 3.3266T *PUBG*-led corporate revenue with *inZOI* standalone.)* `[S28][S29]` |
| **Method and assumptions** | Anchored on Krafton's verified 1M one-week floor plus Gamalytic and VG Insights / Sensor Tower Steam trackers (1.3M–1.85M+ units). Bounded arithmetic applies illustrative blended gross realizations strictly below the $39.99 MSRP—**~$34.6 (low: 1.3M × $34.6 ≈ $45M)**, **~$37.4 (base: 1.55M × $37.4 ≈ $58M)**, and **~$37.8 (high: 1.85M × $37.8 ≈ $70M)**—reflecting regional pricing and occasional sales (zero paid DLC during EA). **Critical qualification:** Unadjusted gross estimates **do not deduct Valve's ~20%–30% platform cut, VAT, or refunds**, and Steam trackers rely on **correlated review-count models** rather than audited Krafton title breakdowns `[S05][S29]`. |
| **Confidence and uncertainty** | **High confidence** in the 1M+ week-1 commercial breakout ($35M–$40M+ opening week alone) and >95% post-launch Steam CCU drop; **moderate precision** on exact 2025–2026 cumulative standalone net revenue; **zero disclosure** on inZOI Studio's internal development burn. |
| **Costs and sustainability** | Spun off at **~140 employees** building custom UE5 + NVIDIA ACE R&D while shipping two years of 100% free Early Access expansions (*Cahaya*, *Spotlight*, ModKit, Lua) `[S02][S10][S15]`. Financially cushioned both by `$45M–$70M+` in EA gross receipts and Krafton's profitable *PUBG* balance sheet ahead of an H1 2027 PC 1.0 + PS5 commercial relaunch `[S16][S28]`. |
| **Judgment** | **Commercial launch breakthrough and viable long-term franchise bet for Krafton—still proving post-1.0 retention durability.** Proved massive pent-up global demand for a *Sims* challenger ($45M+ EA gross before 1.0 or PS5), while demonstrating that photorealistic demos sell copies upfront whereas deep social mechanics and mods decide long-term staying power `[S04][S29][S30]`. |

### Economic explanation

*inZOI* proved there is **enormous pent-up global demand ($45M–$70M+ est. Early Access gross alone)** for a next-generation life simulator breaking EA's 25-year *Sims* monopoly `[S04][S29]`. Yet its 95% two-month CCU plunge underscores a brutal truth: **stunning UE5 visuals and AI demos sell the first million copies, but only deep social simulation and modding retain players** `[S29][S30][S32]`. By funding ~140 developers through two full years of free Early Access expansions (*Cahaya*, *Spotlight*, High School, Businesses, Lua ModKit) on Krafton's *PUBG*-fortified balance sheet ahead of an H1 2027 PC 1.0 + PS5 launch, Krafton is treating Early Access as a multi-year franchise-foundation investment rather than a cash-grab `[S02][S04][S15][S16][S28]`.

---

## 12. Reception, player testimony, and enjoyment vs. abandonment (R12)

### Named Written Editorial Reviews (Early Access Launch, March 2025)
*Aggregate consensus: **OpenCritic ~77/100** (boosted by positive outliers); broader aggregator blends **~70–72/100** `[S30]`.*

1. **IGN — Sarah Thwaites (March 28, 2025 — `6/10`, *"Okay"*):** Praised deep character creator, approachable build tools, and imaginative Karma drama; faulted *"a mish-mash of unfinished ideas,"* awkward conversation prompts, inconsistent AI, and a thin diorama loop `[S30]`.
2. **GameSpot — Jessica Cogswell (March 20, 2025 — `6/10`, *"Pretty Vacant"*):** Praised next-gen visual showcase and creation tools while concluding the underlying simulation felt hollow and vacant `[S31]`.
3. **PC Gamer — Mollie Taylor (March 19, 2025 — Unscored):** Criticized *"all style, no substance"*—an overwhelming feature checklist lacking emotional payoff, smooth organic neighbor follow-ups, or *The Sims*' storytelling warmth, plus uncanny slider risks `[S32]`.
4. **GamesRadar+ — Miri Teixeira (March 19, 2025 — Unscored):** Lauded best-in-class CAZ and architectural texture tools, but blasted the world as *"a soulless imitation of the worst parts of The Sims"* bordering on *"dystopian, empty consumerist life"* `[S33]`.
5. **Rock Paper Shotgun — Jay Castello (March 26, 2025 — Unscored, *"Soulless simulation"*):** Praised polish and tool ambition while faulting vapid, corporate-feeling interactions lacking humor and soul `[S34]`.
6. **TechRadar — Dashiell Wood (March 24, 2025 — Unscored):** Praised UE5 fidelity across Dowon and Bliss Bay but called the barebones early simulation his *"most disappointed"* experience in years relative to hype `[S35]`.
7. **TheGamer — Meg Pelliccio (March 20, 2025 — `4/5`):** Celebrated visuals, customization, and build mode as an instant draw for life-sim fans while noting long-term staying power depends on updates `[S36]`.
8. **Game Rant — Dalton Cooper (March 2025 — `9/10`, positive outlier) & VGC — Chris Scullion (March 20, 2025 — Review-in-Progress):** Hailed *inZOI* as the first credible AAA *Sims* challenger, spotlighting photorealism and AI 3D-printer creation `[S37][S38]`.
9. **PCGamesN (March 2025) & Eurogamer (March 2025):** PCGamesN dubbed it *"the chaotic evil Sims rival"* for UGC chaos while Eurogamer called launch a visually dazzling but mechanically thin *"mixed bag"* `[S39]`.

### Steam Player Sentiment & Recovery Arc (`App ID 2456740`)
- **Arc (Mar 2025 – Dec 2026):** Opened **Very Positive (~83–86%)** → dipped toward Mixed/Mostly Positive mid-2025 on Early Access emptiness & Smart Zoi loops → stabilized in late 2026 at **Mostly Positive (~77%–79%)** across **~15,000–26,000+ total reviews** (filter-dependent), with **Recent Reviews back to Very Positive** and Dec 2026's free *Spotlight* DLC tracking **~78%–86% Very Positive** `[S03][S29]`.
- **Top Player Praises:** Best-in-class character/build creation, free Early Access DLCs (*Cahaya*, *Evermont/Spotlight*), transparent dev leadership (Denuvo reversal, Kjun letters), and strong 2026 content cadence `[S08][S15][S29]`.
- **Top Player Criticisms:** "Pretty dollhouse" thinness vs. 10 years of *Sims 4* packs; heavy UE5/Lumen specs & stutters locking out casual laptops; Smart Zoi GPU lock-in and compulsive loops; and ongoing **generative AI ethics debates** despite Krafton's disclosure of ~20M CC images & ~46,000 owned/licensed 3D models `[S20][S24][S25]`.

### Why play is enjoyable, compelling, repetitive, or abandoned
- **Enjoyment loop:** Creative expression—sculpting lifelike Zois, building sleek modern apartments with AI-printed props, staging City Edit vibes, and returning for major free DLC cities (*Cahaya*, *Evermont*) `[S04][S10][S15]`.
- **Repetition & abandonment:** Once character creation and home decorating finish (~10–20 hours), thin day-to-day interpersonal friction, sterile conversations, and clunky Smart Zoi loops push players into hibernation until major simulation patches or new Lua mods refresh live play `[S24][S29][S32]`.

---

## 13. Creation, modding, and R15 investigation (R15)

- **Screening Verdict:** **`yes` (Windows PC [Steam] and Apple Silicon macOS [added Dec 2026]; PS5 console version deferred to H1 2027 1.0; assessed December 25, 2026)** — One of the most deliberate, multi-tier official modding & UGC ecosystems built inside Unreal Engine 5, spanning **7,800+ official CurseForge mods** and **1,500+ unofficial Nexus Mods** by late 2026 `[S09][S15][S40][S41]`.

### 1. Three-level creation split & platform vs. creator boundary
- **Level 1 — In-Game UGC (*Canvas*, `canvas.playinzoi.com`):** Built directly into CAZ and Build Mode for zero-install sharing of Zois, outfits, AI textures, rooms, and houses (**1.2M+ users, 470K uploads Day 1**) `[S04][S21]`.
- **Level 2 — Official Asset & Data Modding (*inZOI ModKit* + *CurseForge*):** Free UE5 plugin launched June 13, 2025 via Epic Games Store with official **Blender & Maya plugins**, a **JSON Data Editor UI**, and integrated **CurseForge** in-game browser (**7,800+ mods** by late 2026) `[S09][S40]`. Expanded across 2025–2026 to cover faces, hair, buildings, conversations, animations, **hot-loading without restarting** (v0.7.0), **mid-save toggling**, and **macOS mod support** (v0.12.0) `[S12][S14][S15]`.
- **Level 3 — Native Lua Scripting & Unofficial UE4SS Scene:** **v0.11.0 (Oct 2026)** introduced **native Lua script modding** with a built-in Lua editor explicitly supporting AI coding assistants via **Model Context Protocol (MCP)**, boosted by an **$8,000 Script Mod Starter Sprint** (Nov–Dec 2026) `[S14][S15]`. Krafton's proprietary UE5 C++ engine source remains closed: official modding exposes bounded asset/JSON/Lua surfaces, while outside official moderation **Nexus Mods** hosts **1,500+ mods** including engine/visual overrides, adult/NSFW packs barred from CurseForge, and **UE4SS** (`dwmapi.dll` injection) scripts `[S41][S42]`.

| Platform / engine provides (*inZOI* / Krafton / CurseForge) | Creator / modder must supply |
| --- | --- |
| Free **inZOI ModKit** (UE5 plugin, Blender/Maya exporters, JSON Data Editor, native **Lua editor** + MCP hooks) `[S09][S14]` | 3D meshes/textures, custom animations, JSON tuning, or Lua gameplay scripts |
| **Canvas** instant preset sharing & in-game **CurseForge** browser with **hot-loading** and **mid-save toggling** `[S12][S15][S21]` | Compliance with CurseForge safety/IP/SFW moderation rules (essential for future console mod parity) `[S16][S40]` |
| Official incentives ($8,000 *Script Mod Starter Sprint*) & Denuvo-free binary `[S08][S15]` | Ongoing maintenance across rapid Early Access engine jumps (e.g., UE5.6 in v0.8.0) `[S13]` |

### 2. Mod taxonomy, scope, and creation workflows
- **Four active mod categories:** (a) **Custom Content (CC) fashion, hair, & furniture** via ModKit/Blender/CurseForge; (b) **Engine, performance & visual overrides** (enablers, stutter fixes, post-processing removal via Nexus Mods); (c) **Native Lua simulation/UI scripts** (autonomy timing, custom businesses, in-game social feeds, career overrides); and (d) **Unofficial UE4SS & adult/uncensored packs** on Nexus Mods `[S40][S41][S42]`.
- **Constructed novice workflow (ModKit + CurseForge):** Install **inZOI ModKit** from Epic Games Store; author an outfit or furniture mesh in Blender using official exporters (or tweak stats in the JSON Data Editor), drop into the local mods folder, **hot-load** live inside a running session without restarting, and one-click publish to **CurseForge** so Steam and macOS players can install and hot-load it (with v0.12.0 also enabling mid-save toggling for non-graphic/non-audio script and data mods) `[S09][S12][S15]`.
- **Constructed expert workflow (Lua + MCP or Nexus UE4SS):** Author gameplay logic in the v0.11.0 **Lua editor** (optionally paired with MCP coding agents), validate against live saves via hot-loading, and submit to CurseForge's Script Mod catalog—or, for engine-level rendering/NSFW hooks outside CurseForge guidelines, package unsigned `.pak` / UE4SS Lua hooks loaded via *InZOI Mod Enabler* on Nexus Mods. Across both channels, individual mods are composed alongside compatibility patches, in-game **Mod Conflict Checker (MCC)** diagnostics, and curated CurseForge/Nexus modlists; mod creators own pack, Lua, and UE4SS bug reports while inZOI Studio owns base ModKit and Lua runtime engine bugs `[S14][S40][S41][S42]`.

### 3. Concrete 2025–2026 mod profiles (verified Nexus & CurseForge catalog)

| Mod & creator | Type | What it changes and why it matters |
| --- | --- | --- |
| ***InZOI Mod Enabler*** (**FrancisLouis**) `[S42]` | Core loader (Nexus) | Unlocks loading unsigned custom `.pak` mods from the `~mods` directory, forming the backbone of the pre-ModKit and off-CurseForge Nexus scene. |
| ***Enhanced InZOI Visuals*** & ***Higher Quality Skin and Faces*** (**FrancisLouis**) `[S42]` | Visual / texture overrides | Strip aggressive chromatic aberration/vignette, fix "oily" hair sheen, boost draw distance, and restore high-res skin/face textures scaled down in early EA builds. |
| ***Mods Manager for inZOI*** (**MerryJoyKey / MjKey**) `[S42]` | Open-source mod manager | Desktop utility simplifying organization, toggling, and conflict inspection across local Nexus/custom packages. |
| ***Inzoi Stability and Performance Config*** (**KLLME23**) & ***Fast Launch*** (**Instanity**) `[S42]` | Performance / QoL | Tune UE5 shader/asset streaming to cut traversal stutters and bypass lengthy startup logos—directly targeting UE5's biggest launch complaints. |
| ***Yet Another Shower Blur Removal*** (**kippjett**) & ***inZOI No Mesh Undergarment Mod*** (**SexyZoi**) `[S42]` | Adult / mesh overrides (Nexus) | Exemplify why a bifurcated Nexus ecosystem persists alongside official CurseForge: realistic anatomy/uncensoring overrides barred from CurseForge's SFW storefront. |
| **CurseForge Lua autonomy & social-app scripts** (v0.11.0+ ecosystem) `[S14][S40][S41]` | Native Lua gameplay scripts | Adjust 24-hour action durations, trim autonomy delays, add in-game Instagram-style city feeds, and run in-game **Mod Conflict Checker (MCC)** diagnostics. |

### 4. Compatibility, conflicts, save durability, and Early Access breakage
- **Engine-jump breakage case:** Moving the live Early Access build to **Unreal Engine 5.6 in v0.8.0 (April 2026)** alongside rapid bi-monthly updates broke earlier unsigned `.pak` assets, UE4SS hooks, and memory offsets until community tools like *InZOI Mod Enabler* and *Mod Conflict Checker* updated `[S13][S41][S42]`.
- **Save-removal risk:** Although v0.12.0 added **mid-save mod toggling** for non-graphic/non-audio script and data mods, removing heavy custom career, trait, or furniture Lua mods mid-save can still orphan household references or strip custom lot items unless reverted cleanly `[S15][S41]`.
- **Storefront friction:** Distributing **inZOI ModKit exclusively through the Epic Games Store** forces Steam players who want to author official mods to maintain a separate Epic toolchain `[S09]`.

### 5. Ecosystem governance, distribution, permissions, and IP/safety
- **Bifurcated curation model:** **CurseForge** enforces strict SFW content policies, malware scanning, and IP/copyright vetting—explicitly aligned with Krafton's future **PS5 console mod compatibility** ambitions `[S16][S40]`. **Nexus Mods** absorbs unrestricted engine tweaks, UE4SS hooks, and adult/NSFW content `[S41][S42]`.
- **Celebrity-likeness & copyright enforcement:** Because photorealistic Create-a-Zoi and the AI 3D Printer let users recreate real celebrities and trademarked brands within minutes, Krafton actively moderates **Canvas** and CurseForge takedowns for likeness/IP violations and harmful UGC `[S06][S21]`.

### 6. Creator & platform incentives
- **Direct financial rewards:** Official CurseForge creators earn recurring payouts via **CurseForge Authors Rewards**, supplemented by Krafton's direct **$8,000 *Script Mod Starter Sprint*** (Nov–Dec 2026) designed to jump-start the v0.11.0 Lua scripting library `[S15][S40]`.
- **Unpaid maintenance burden:** Despite hot-loading and MCP tooling, volunteer Nexus and CurseForge maintainers still shoulder heavy unpaid patch-chasing costs across rapid Early Access engine iterations (UE5 → UE5.6 → upcoming 1.0) `[S13][S42]`.

### 7. Transferable principles & explicit Open Legend boundaries
- **High-value transfer:** *inZOI*'s **hot-loading**, **mid-save mod toggling**, **JSON Data Editor**, **built-in Canvas preset sharing**, and immediate **Denuvo removal** demonstrate how frictionless authoring turns players into prolific creators `[S08][S12][S15]`.
- **Hard Open Legend boundaries:** Open Legend explicitly rejects arbitrary native DLL injection (such as Nexus's `dwmapi.dll` UE4SS hooks) and untrusted arbitrary runtime code execution, keeping authored/generated worlds strictly inside validated trusted data families ([Boundaries](../../../../AGENTS.md#boundaries))—and during active development refuses legacy migration or backward-compatibility scaffolding ([Development save policy](../../../../AGENTS.md#development-save-policy)).

---

## 14. Transferable inspiration and limits for Open Legend (R13)

*Research hypotheses and design comparisons only—not approved Open Legend requirements or new tasks.*

| Observed *inZOI* pattern | Concrete opportunity for Open Legend | Failure mode / what NOT to copy | Existing Open Legend owner |
| --- | --- | --- | --- |
| **Smart Zoi 0.5B local SLM ("Zoi Pen" + inner thoughts + nightly reflection diary)** | Validates *memory-consolidation reflection* and readable character intent as powerful life-sim hooks—yet proves a **tiny ungrounded 0.5B SLM pasted onto shallow mechanics produces "lobotomy loops" and flavor-text rationalizations** | Never let an LLM/SLM override deterministic survival/schedule invariants, never lock core character intelligence to NVIDIA CUDA GPUs, and never paste prose over thin world verbs | [Agent agency](../../../../docs/agent-agency.md) · [Memory architecture](../../../../docs/memory-architecture.md) · [Compelling characters](../../../../docs/projects/compelling-characters-feature-spec.md) · [AI providers](../../../../docs/ai-providers.md) |
| **v0.10.0 explicit UI tagging of AI-driven actions & nightly diary legibility** | Make *why* an Open Legend character acted (a witnessed event, memory, agreement, or need) legible to players through concrete behavior and speech—not opaque black-box ticks | Avoid noisy floating thought-bubble spam that breaks grounded immersion or exposes contradictory prose | [Perceived world events](../../../../docs/perceived-world-events.md) · [Narration and conversations](../../../../docs/narration-and-conversations.md) |
| **Photorealistic UE5 "pretty dollhouse" trap & Lumen laptop wall** | Prioritize **deep social causality, witnessed memory, and hardware accessibility** over photorealistic mannequin polish that drains framerate and flattens warmth | Never ship a wide checklist of disconnected activities before core human relationships and daily life feel genuinely alive | [Unreal Engine 5 for founders](../../../../docs/unreal-engine-5-for-founders.md) · [Performance](../../../../docs/performance.md) · [World presentation](../../../../docs/world-presentation.md) |
| **Canvas + ModKit + hot-loading + mid-save toggling + Denuvo removal** | Shows how dramatically lower-friction authoring (hot-loading, clean data schemas, built-in sharing, and transparent anti-DRM trust) accelerates creator ecosystems | Do not copy arbitrary unsafe DLL injection (UE4SS) or unvalidated runtime scripting; keep Open Legend authored worlds strictly inside trusted validated schemas | [Extensibility roadmap](../../../../docs/extensibility-roadmap.md) · [Boundaries](../../../../AGENTS.md#boundaries) |

---

## 15. Sources, coverage map, and reading routes (R14)

### Requirement-to-section coverage map

| ID | Coverage |
| --- | --- |
| **R01** | §1 (inZOI Studio/Krafton, Kjun Kim, UE5→UE5.6, Steam `2456740`, Mar 2025 EA through Dec 2026 v0.12.x *Spotlight*/Evermont, Mac Aug 2025, PS5 + 1.0 H1 2027) |
| **R02** | §2 (8 Needs, 18 Traits, Urges, 60-pt Values, 9 Life Stages, Karma/Ghosts/Crime, City Edit, Active/Rabbit-Hole Careers, 4 cities, CAZ/AI tools, absences) |
| **R03** | §3 (Zoi cognitive stack, Creation/UGC stack, Cities & Meow economy) |
| **R04** | §4 (Meow domestic loop, generational goals, dollhouse retention drop-off) |
| **R05** | §5 (6 constructed situations including Smart Zoi's *Zoi Pen*/diary, AI 3D Printer + Canvas, City Karma noir spiral, Lua hot-load modding, Smart Zoi lobotomy/perf failure, and launch "pretty dollhouse" cliff) |
| **R06** | §6 (deep Smart Zoi technical dissection: 0.5B Mistral-NeMo-Minitron SLM, ~1 GB VRAM, RTX/CUDA lock-in, loops vs 2026 v0.10.0 overhaul) |
| **R07** | §7 (UE5 Nanite/Lumen hardware wall, live-mode UI ergonomics & photorealism tone paradox, spatial gibberish audio, KRAFTON MUSIC soundtrack) |
| **R08** | §8 (spoiler scope note; AR Company intern framing, Psycat, Dowon/Bliss Bay/Cahaya/Evermont institutional contrasts, Karma/Afterlife ghosts, corporate-gloss critique) |
| **R09** | §9 (Dec 2024 studio spinoff to ~140 staff, Denuvo reversal, 2026 Fundamentals First pivot, PS5/1.0 alignment, Canvastown/Fate Engine R&D) |
| **R10** | §10 (*Life by You* cancellation timing, two viral demos, #1 Steam wishlists, "$39.99 + free EA DLC") |
| **R11** | §11 (full 9-field October 13 commercial table + economic explanation: 1M in 1 week, strict split between Krafton KRW 3.3266T corporate rev and *inZOI*'s modeled $45M–$70M+ Steam gross, 87.4k peak → 2k–4k baseline with DLC spikes) |
| **R12** | §12 (9+ individually cited named written reviews across IGN, GameSpot, PC Gamer, GamesRadar+, RPS, TechRadar, TheGamer, Game Rant, VGC, PCGamesN/Eurogamer + Steam recovery arc & enjoyment/abandonment analysis) |
| **R13** | §14 (Open Legend transfer table mapped directly to Open Legend AI/memory/agency/UE5/extensibility owners) |
| **R14** | §15 (coverage map, reading routes, annotated source register `[S01]`–`[S42]`, retrieval boundary) |
| **R15** | §13 (full 7-part R15 investigation: affirmative `yes` modding gate with platform/date, Canvas/CurseForge/Nexus 3-tier ecosystem, Lua + MCP, 6 verified named Nexus/CurseForge mod profiles, UE5.6 breakage, governance/celebrity IP, $8,000 sprint/incentives, Open Legend boundaries) |

### Reading routes
- **Open Legend AI-NPC priority route (5 minutes):** §5 (situations 1 and 5), §6 (Smart Zoi 0.5B SLM architecture & failure modes), and §14 (Open Legend lessons).
- **Modding & creator platform study:** §10 (Canvas launch flywheel) and §13 (all 7 R15 parts: ModKit, Lua + MCP, hot-loading, named mods, CurseForge vs Nexus split).
- **Commercial & retention reality check:** §§11–12 (1M week-1 launch vs 95% CCU cliff and 2026 Fundamentals First recovery).

### Annotated sources (retrieved via grounded web search, December 25, 2026)

*Retrieval boundary: External facts gathered via grounded web search summaries on December 25, 2026 without live client execution or direct out-of-sandbox page scraping. Verified outlets, authors, dates, App IDs, and domains are cited without fabricating URL slugs.*

- **[S01]** Wikipedia (`wikipedia.org`) & Krafton announcements (`krafton.com`): Nov 2023 G-STAR reveal, inZOI Studio, UE5 foundation, core life-sim pitch.
- **[S02]** *Maeil Business Newspaper* (`mk.co.kr`) & Krafton IR (`krafton.com`): December 2024 **inZOI Studio** corporate spinoff (~50 → ~140 staff) under CEO/Director **Hyungjun "Kjun" Kim** (*Aion*, *Elyon*).
- **[S03]** SteamDB (`steamdb.info`, App ID `2456740`): March 28, 2025 Early Access launch (`87,377` peak CCU), review count (~15k–26k+) and ~77%–79% Mostly Positive late-2026 standing.
- **[S04]** Official Krafton press release (`krafton.com`, April 4, 2025): **1,000,000+ copies sold in 1 week** (#1 Steam Global Top Sellers in 40 minutes), **1.2M+ Canvas users & 470,000+ Day-1 uploads**.
- **[S05]** *PC Gamer* (`pcgamer.com`) & `playinzoi.com`: **$39.99 USD** Early Access price and Krafton/Kjun's pledge that all Early Access DLCs are 100% free to claim during Early Access and permanently retained after 1.0.
- **[S06]** SteamDB (`steamdb.info`) & *PC Gamer* (`pcgamer.com`): Aug 21–26, 2024 *Character Studio* demo (18,657 CCU), Mar 20–27, 2025 *Creative Studio* demo (11,924 CCU), #1 Steam Most Wishlisted following Paradox's June 2024 *Life by You* cancellation, and Canvas celebrity-recreation virality.
- **[S07]** NVIDIA Official Blog (CES 2025, `nvidia.com`): Joint Krafton/NVIDIA reveal of **Smart Zoi** ("Co-Playable Character" / CPC) via **NVIDIA ACE**.
- **[S08]** *Insider Gaming* (`insider-gaming.com`) & *Eurogamer* (`eurogamer.net`, March 25–26, 2025): Undisclosed Denuvo DRM discovery in *Creative Studio* and Kjun's <48-hour permanent removal ahead of launch.
- **[S09]** Steam News (`steampowered.com`) & *Sims Community* (`simscommunity.info`, June 13, 2025): v0.2.0 launch, free **inZOI ModKit** (Epic Games Store + Blender/Maya plugins + JSON Data Editor), and gender/attraction updates.
- **[S10]** Krafton Press Release & Steam News (August 20, 2025): v0.3.0, free ***Island Getaway*** DLC (**Cahaya** archipelago, farming, mining, snorkeling, crushes/divorces), and native **Apple Silicon (M2+) macOS** release.
- **[S11]** `playinzoi.com` & Steam News (Oct–Dec 2025): v0.4.0 (3-day playable ghosts, cemeteries, funeral homes) and v0.5.0 (player-run businesses, crime & jail, family trees, multitasking).
- **[S12]** `playinzoi.com` & *Sims Community* (Feb–Mar 2026): 2026 **"Fundamentals First"** roadmap, v0.6.0 (Canvas filters, Smart Zoi tuning), and v0.7.0 1st Anniversary (SSGI, flower shops/theaters, **hot-loading mods**).
- **[S13]** `playinzoi.com` & Steam News (Apr–Sep 2026): v0.8.0 (**UE5.6 upgrade**, Simulation Presets, Performance Safeguard, 10+ careers), v0.9.0 (Active High School), and v0.10.0 (vacations, restaurants, **Smart Zoi contextual decision overhaul + UI icons**).
- **[S14]** `playinzoi.com` & Steam News (October 2026): v0.11.0 **native Lua script modding**, built-in Lua editor, and **Model Context Protocol (MCP)** AI scripting assistant hooks.
- **[S15]** `playinzoi.com` & Steam News (December 2, 2026 + v0.12.1–v0.12.3): v0.12.0 + free ***inZOI: Spotlight*** DLC (**Evermont** city, celebrity/acting stardom, curved walls, mid-save mod toggling [non-graphic/non-audio script & data mods], memory logs, Mac mod support, **$8,000 Script Mod Starter Sprint**).
- **[S16]** `playinzoi.com` & *PCGamesN* (`pcgamesn.com`, 2026): **PlayStation 5** aligned with **PC Version 1.0 in H1 2027** (Xbox Series X|S *"under consideration"*), plus **Canvastown** & **Fate Engine** R&D tracks.
- **[S17]** `playinzoi.com` & Fandom Wiki (`fandom.com`): 8 Core Needs (incl. Recognition), 18 Enneagram Traits + 2 Temperaments, Urges, 60-pt Values, Ambitions, 9 Life Stages.
- **[S18]** *IGN* (`ign.com`) & Fextralife (`fextralife.com`): Blue/Red Karma, City Karma Report, and **Manage City / City Edit** god sliders (billboards, pollution, wildlife, accident rates).
- **[S19]** `playinzoi.com` & Fextralife (`fextralife.com`): Career App, Active vs. Rabbit-Hole careers, **Meow** currency (plus reward coins), Dowon & Bliss Bay city profiles.
- **[S20]** Krafton AI disclosures (`krafton.com`) & *PCGamesN*: **AI 3D Printer**, on-device **AI Texture Generator** (trained on ~20M CC images & ~46,000 owned/licensed 3D meshes), Video-to-Motion, iPhone Live Link Face, and generative-AI ethics debates.
- **[S21]** `canvas.playinzoi.com`: Official **Canvas** in-game/web preset sharing hub and IP/celebrity-likeness moderation.
- **[S22]** NVIDIA ACE technical docs (`nvidia.com`), *PC Gamer*, & Tech-Critter: Confirmed **0.5B Mistral-NeMo-Minitron** local SLM (`Minitron 0.5b Smartzoi`, ~1 GB VRAM; contrasted with NVIDIA's 2B/4B/8B models in *PUBG Ally*/*MIR5*), **NVIDIA RTX 8 GB+ / CUDA lock-in** (excluding AMD, Intel Arc, macOS).
- **[S23]** *Eurogamer* (`eurogamer.net`) & `playinzoi.com`: **Zoi Pen** prompt (~20–100 words), live inner-thought bubbles, nightly sleep-reflection diary mechanics.
- **[S24]** Steam Community (`steamcommunity.com`) & Reddit (`reddit.com`, 2025–2026): Smart Zoi FPS/stutter impact, compulsive **"lobotomy loops"** (sweeping streets, staring into mirrors, cooking untouched plates, reading nonstop despite hating books), and "superficial wrapper" critiques.
- **[S25]** CheckFPS & technical benchmarks: UE5 Nanite/Lumen GI performance cost (~20%+ FPS on Ultra vs. Medium), CPU crowd bottlenecks, traversal stutters, and high hardware floor vs. *The Sims 4*.
- **[S26]** KRAFTON MUSIC & audio previews: Fictional gibberish language with floor-aware spatial occlusion; soundtrack contributors **Ashley Alisha, K.Chozen (Kevin Cho), Keymaker, and Hyun** (*"Step Beyond"*).
- **[S27]** `playinzoi.com` & Fandom Wiki: **AR Company** intern premise, **Psycat** boss & *Psycat's Guide* cheat/tip framing, early car-accident bug patches.
- **[S28]** Krafton Investor Relations (`krafton.com`, 2025–2026): Q1 2025 consolidated revenue `KRW 874.2B` / op profit `KRW 457.3B`; **FY2025 record consolidated revenue `KRW 3.3266T`** (led by *PUBG*, crediting *inZOI* as a key new PC pillar).
- **[S29]** SteamCharts (`steamcharts.com`), SteamDB (`steamdb.info`), Gamalytic (`gamalytic.com`), & VG Insights / Sensor Tower: Post-launch CCU curve (87,377 → Apr 9,416 → May 2,168 → 2k–4k baseline; 8,881 Aug 2025 & 6,600+ Dec 2026 spikes), ~1.3M–1.8M+ est. Steam sales, Dec 2026 *Spotlight* ~78%–86% Very Positive reception.
- **[S30]** *IGN* — **Sarah Thwaites** (March 28, 2025, **6/10**, *"Okay"*, `ign.com`) & OpenCritic (~77/100): Deep CAZ/build tools vs. *"mish-mash of unfinished ideas"* and thin diorama loop.
- **[S31]** *GameSpot* — **Jessica Cogswell** (March 20, 2025, **6/10**, *"Pretty Vacant"*, `gamespot.com`): Visual showcase vs. hollow simulation.
- **[S32]** *PC Gamer* — **Mollie Taylor** (March 19, 2025, unscored, `pcgamer.com`): *"all style, no substance,"* neighbor-tracking UI friction, and uncanny photorealism risk.
- **[S33]** *GamesRadar+* — **Miri Teixeira** (March 19, 2025, unscored, `gamesradar.com`): Best-in-class CAZ/textures vs. *"dystopian, empty consumerist life."*
- **[S34]** *Rock Paper Shotgun* — **Jay Castello** (March 26, 2025, unscored *"Soulless simulation"*, `rockpapershotgun.com`): Polished tools vs. vapid, corporate-feeling interactions.
- **[S35]** *TechRadar* — **Dashiell Wood** (March 24, 2025, unscored, `techradar.com`): UE5 fidelity in Dowon/Bliss Bay vs. disappointing barebones launch simulation.
- **[S36]** *TheGamer* — **Meg Pelliccio** (March 20, 2025, **4/5**, `thegamer.com`): Instant visual/build draw tempered by Early Access longevity questions.
- **[S37]** *Game Rant* — **Dalton Cooper** (March 2025, **9/10**, `gamerant.com`): Positive outlier hailing first credible AAA *Sims* challenger.
- **[S38]** *VGC* — **Chris Scullion** (March 20, 2025, Review-in-Progress, `videogameschronicle.com`): Photorealism and AI 3D-printer creation highlights.
- **[S39]** *PCGamesN* (`pcgamesn.com`) & *Eurogamer* (`eurogamer.net`, March 2025): *"chaotic evil Sims rival"* UGC chaos, Kjun photorealism-vs-comedy admissions, and *"mixed bag"* launch assessment.
- **[S40]** CurseForge *inZOI* Hub (`curseforge.com`, 2025–2026): Official integrated mod browser (~7,800+ mods by late 2026), SFW/malware moderation, and Authors Rewards monetization.
- **[S41]** Nexus Mods *inZOI* Hub (`nexusmods.com`, 2025–2026): ~1,500+ community mods, UE4SS (`dwmapi.dll`) script mods, *Mod Conflict Checker (MCC)*, and Lua autonomy/social-feed tooling.
- **[S42]** Nexus Mods verified individual mod listings (`nexusmods.com`, 2025–2026): **FrancisLouis** (*InZOI Mod Enabler*, *Enhanced InZOI Visuals*, *Higher Quality Skin and Faces*, *Remove Heart VFX*), **MerryJoyKey / MjKey** (*Mods Manager for inZOI*), **Instanity** (*Fast Launch*), **KLLME23** (*Inzoi Stability and Performance Config*), **kippjett** (*Yet Another Shower Blur Removal*), **SexyZoi** (*inZOI No Mesh Undergarment Mod*).
