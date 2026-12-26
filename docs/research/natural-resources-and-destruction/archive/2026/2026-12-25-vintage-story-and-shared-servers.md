# Vintage Story and shared servers: trees, rock and a damaged commons

Scope: how Vintage Story handles trees, ore, wood products and cave-ins, what tree-felling mods change, and how long-lived Minecraft-style servers cope with stripped land. Research date: December 25, 2026.

Wiki rules below are community documentation, not play tests. Forum posts are individual opinions. Text marked **Interpretation** is ours.

## Vintage Story

Vintage Story is a survival game by Anego Studios about slow technological progress from stone tools to steel. One of its players described it as based on [TerraFirmaCraft](https://www.vintagestory.at/forums/topic/2393-cave-ins-and-wood-mining-support-beams), a Minecraft mod.

### Trees

Bare hands cannot fell a tree. The player [collects sticks from leaves by hand](https://wiki.vintagestory.at/Tree) and needs at least a stone axe for the trunk. The axe works on one block for a long time, and then [everything above comes down with it](https://wiki.vintagestory.at/Axe). Three costs scale with the tree:

- The axe loses as much durability as if each block had been cut separately. Stone axes have 50–100 uses, copper 250, iron 900 and steel 1,800.
- Hardwood takes 30% longer, and tropical hardwood longer still.
- Leaves slow the cut. Stripping them first is faster and gives more seeds and sticks.

This creates a real choice. Felling at once gives wood quickly but few seeds. Clearing the leaves first pays for the replanting.

A planted seed needs [one day to become a sapling, then 10–18 days for most species](https://wiki.vintagestory.at/Tree). Walnut takes 24–32 days, ebony 50–58 and redwood 50–90, all in game days. The largest natural oaks and kapoks cannot be regrown at all. Seeds have no minimum spacing, although crowded trees share leaves and give less.

### Wood as a chain of products

Logs become firewood. For charcoal, the player fills a sealed pit with full stacks of 32 firewood, lights it and closes it [within 30 seconds](https://wiki.vintagestory.at/Charcoal_pit). It burns for 18 game hours. Each stack gives 4–7 charcoal, 5.5 on average. Charcoal burns at 1,300°C, which makes it the first fuel hot enough for copper. An air gap or a partly filled stack ruins the batch (page verified for 1.20.7).

Oak or acacia logs soaked for 24 hours make [tannin for leather](https://wiki.vintagestory.at/Tannin). Resin, needed for windmills, leaks from about [1 in 100 log blocks in wild pines and refills every 7 days](https://wiki.vintagestory.at/Resin). Planted pines never produce it. A wild resin tree is therefore worth more standing than cut.

### Finding ore

Loose ore pieces on the ground [mark a deposit directly below](https://wiki.vintagestory.at/Mining). Forty copper nuggets make the first pickaxe and hammer. Deeper ore needs a prospecting pick, which has two modes in version 1.22.7:

- **Area reading.** Three rock samples, each at least 4 blocks apart, give a rating from "Miniscule" to "Ultra High". This is the chance used when the world was made. It does not prove that ore is there, and it does not fall after mining.
- **Close reading.** One sample counts the ore blocks within 6 blocks in every direction.

The area reading is the main complaint. In a [September 2025 thread](https://www.vintagestory.at/forums/topic/17411-prospecting-is-a-broken-system-being-replaced-by-mods-let%E2%80%99s-fix-it/), a player who dug to bedrock at the two best iron readings found nothing, spent about five hours, and finally used Creative mode. Two companions had already given up on prospecting. Replies defended the tool as a probability reading that others were misreading.

### Cave-ins

Version 1.19 added cave-ins. Solid or cracked rock [can fall when it is broken or placed without support](https://www.vintagestory.at/blog.html/news/v1190-pre1-dejank-redux-r367/), and wooden beams hold it. The setting is [off by default except in the Wilderness Survival mode](https://wiki.vintagestory.at/World_Configuration). Falling soil is another option, also off by default; sand and gravel do fall.

Players disagree about the result. One found that [digging from the top down avoids nearly every collapse](https://www.vintagestory.at/forums/topic/14874-cave-in-mechanics-are-too-easily-prevented/), so beams are rarely needed. Another reported that rock labelled [100% unstable stayed up for months](https://www.vintagestory.at/forums/topic/15163-just-not-getting-cave-ins/). A third called the system [buggy and unfinished](https://www.vintagestory.at/forums/topic/21325-cave-ins-but-i-already-played-alot-without-them/).

TerraFirmaCraft has the stricter ancestor. Mining raw rock near unsupported rock [can start a collapse, and a horizontal beam protects a 9 × 5 × 9 block area](https://terrafirmacraft.github.io/Field-Guide/18/en_us/mechanics/support_beams.html) (guide for Minecraft 1.18). A former player said this worked well in dug tunnels but [ruined natural caves](https://www.vintagestory.at/forums/topic/2393-cave-ins-and-wood-mining-support-beams), and that thin ore layers make beams poor value in Vintage Story.

**Interpretation:** Make a tree worth something while it stands, and let careful cutting pay for replanting. Let surface signs be trustworthy. If a reading is only a probability, say so in the reading. A danger label must match what happens. The counterexample is cave-ins: realism alone did not make them good enough to be on by default.

## What tree-felling mods change

Mods show what players wanted that the base games did not offer.

| Mod | What it changes | Evidence |
| --- | --- | --- |
| [FallingTree](https://modrinth.com/mod/fallingtree), Minecraft | One cut fells the tree. Options for tool wear, slower cutting of large trees, and crouching to cut normally | 13.7 million Modrinth downloads |
| [TimberReplant](https://modrinth.com/plugin/timberreplant), Minecraft | Fells the tree and plants the correct sapling | 42,000 Modrinth downloads |
| [Salty's Falling Trees](https://mods.vintagestory.at/fallingtrees), Vintage Story | The tree resists, tips over and leaves logs and leaves on the ground | 47,000 downloads |
| [Gimme One Seed Plz](https://mods.vintagestory.at/gimmeoneseedplz), Vintage Story | Every tree felled with an axe drops at least one seed | Fixes unlucky trees that give none |

Download counts were read December 25, 2026. They count downloads, not players.

Vintage Story already fells the whole tree, yet a player still called it [convenient but underwhelming](https://www.vintagestory.at/forums/topic/21588-trees-wood-could-use-an-overhaul/) because the logs simply drop. The wish is for a visible fall followed by cutting up the trunk. Salty's mod also shows a risk. A falling tree can knock over others by default, and one user reported [30 seconds of lag and a wave of falling trees spreading over a hundred blocks](https://mods.vintagestory.at/fallingtrees) at the edge of a dense forest.

**Interpretation:** Players asked for one satisfying fall and less repeated chopping, and many accepted tool wear that matches the size of the tree. If one tree can strike another, limit how far the chain can travel.

## How long-lived servers manage damaged land

**Without protection, the starting area is lost first.** 2b2t is a long-running Minecraft server where players may destroy anything. Its wiki says the start began as [forest and desert and is now usually described as a wasteland](https://2b2t.miraheze.org/wiki/Spawn). An early player blamed creeper explosions and poured lava in the first couple of days. This is an extreme case: deliberate destruction, not ordinary gathering.

**Most servers separate living land from land for taking.** On iSV, a community server, [all gathering must happen in resource worlds or the player's own base](https://isv-community.gitbook.io/welcome/all-about-the-isv-minecraft-community-server/districts-and-worlds/resource-worlds). The stated reason is to avoid spoiling land others may claim later. Four such worlds, mostly about 1,000 blocks from center to edge, are wiped on the first Monday of each month, with a reminder beforehand. HomesteadCraft promises a main map that never resets, and [resets its resource worlds every Monday](https://modrinth.com/server/homesteadcraft).

**Protection and undo tools handle harm.** Minecraft's own setting protects a [33 × 33 block square at the start point](https://minecraft.wiki/w/Spawn_protection) by default, but explosives and pistons can get around it. [CoreProtect](https://docs.coreprotect.net/commands/) records changes and can reverse what a named player did over a chosen time. Vintage Story lets each player claim [4 chunks in up to 3 separate areas](https://wiki.vintagestory.at/Land_claiming) by default. HomesteadCraft combines claims with staff who roll back damage by hand.

**A few tools restore only unused land.** [Memento](https://modrinth.com/project/vtOQCXON), a Minecraft server mod, watches where players spend time, preserves those places and regenerates the rest. It had only 558 downloads, so this is a design example, not proof of success. 7 Days to Die has a [built-in version](https://community.thefunpimps.com/threads/chunk-reset-system-dedicated-server-setting.32423), off by default, that spares areas near a land claim or bedroll.

**Some accept a full reset.** One guide for guild servers lists [old creeper holes, abandoned mines and half-built projects](https://guildorder.com/games/minecraft/wiki/world-reset-planning-and-archive-discipline) as reasons to archive the map and start again. It warns that badly announced resets lose members.

**Replanting is mostly manners.** A guide to unwritten server rules tells players to cut the whole tree and replant (search excerpt only, from [Sportskeeda](https://sportskeeda.com/minecraft/unwritten-rules-playing-minecraft-smp)). We found no measured evidence of how often people comply, and no server that restored a stripped starting area by replanting alone.

**Interpretation:** The usual fix, a disposable second world, contradicts Open Legend's promise that a cut stays cut. The useful parts are narrower:

- Protect a small area around arrival points, and block indirect damage as well as direct cutting.
- Let trees seed nearby ground without waiting for goodwill. NPCs can also replant as ordinary work.
- Keep a record of who changed what, so deliberate damage can be reversed without resetting honest work.
- Never use "nobody visited lately" as the only reason to restore land.
- Plan for the starting area to be the most heavily used place in the world.

The counterexample is 2b2t, whose wiki treats its ruined start as [the server's most notorious place and catalogs its monuments](https://2b2t.miraheze.org/wiki/Spawn). Visible damage can become valued history, but only for people who came for that kind of world.

## Evidence limits

- No current developer explanation was found for Vintage Story's felling, prospecting or default-off cave-ins. Forum users offered guesses about the developers' views, which are not reported here as fact.
- Regrowth times for Vintage Story are wiki values in game days, assuming suitable weather. No server deforestation study was found for that game.
- Server examples are published rules, not observed behavior. They were chosen because their rules were readable, so they are not a representative sample.
- TerraFirmaCraft tree growth and landslide rules were not found in a readable source.
- Several pages refused automated reading and were not used beyond labelled search excerpts.
