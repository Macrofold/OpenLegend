# Icarus: falling trees, forest fire and mined-out ore

Scope: how trees, fire and ore behave in Icarus (RocketWerkz, PC), from the 2021 preview to Week 252. Researched December 25, 2026.

## What the player does

The player cuts trees with an axe and chips rock that visibly changes shape with each swing. In a preview with the developer, storms had already wrecked several team bases through falling trees and lightning. [PC Gamer](https://www.pcgamer.com/icarus-preview-hands-on/) Building pieces, tools and character talents then reduce these risks.

- **By axe.** Trunks move as physical objects. One new player's tree bounced off rocks and hit them several times, and they enjoyed it. [Steam, September 2026](https://steamcommunity.com/app/1149460/discussions/0/587311122576810239/)
- **By wind.** A community reading of 3.1.0 game data says 29 storms can topple trees and 41 can damage placed objects. [Pindrop](https://pindrop.gg/icarus/guides/storm-tiers)
- **Protection.** Week 252 notes name a separate resistance to tree-collision damage. [Patch notes](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1845383656383575) Damage formulas and any control over fall direction were not found.

## Fire

Fire was made to spread between trees because it felt wrong when it could not, not because the pacing needed it. Later maps had denser vegetation, which made fires too hard to fight. Building fire was deliberately kept close to steady growth instead of realistic runaway growth. The July 2025 fix made foliage lose all its heat when put out, so it would not relight. [Week 188](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1804977324434426)

## What comes back

Icarus began with timed missions on fresh maps, so permanent damage did not matter much. Open World arrived in October 2022 without general regrowth, although players had already asked for it. [Week 47](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/4706851091175889159)

- **Ore.** In February 2023 the Thumper, a powered machine, began restoring nearby ore. Its noise draws attacks. It does not restore ordinary stone or deep veins. [Week 62](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/5036749277231881981)
- **Trees.** In February 2025 another powered device began regrowing trees within a radius. RocketWerkz chose this over hand planting because it was simpler and helped performance. [Week 169](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1792751526029694)

## What goes wrong

- **Saved changes cost performance.** Every altered tree and rock had to be remembered. Burnt trees were expensive to load, so in May 2024 the studio stopped saving their burnt state and accepted that they would return. [Week 127](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/5768625435398618814)
- **Map repairs undo clearing.** An August 2026 foliage reset fixed floating trees and terrain holes, but regrew plants in cleared bases and paths. The studio now groups such fixes to limit resets. [Week 247](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1842212951301548)
- **Storms seem personal.** A January 2023 complaint describes ten or more trees falling at a time along the player's route, slowly clearing the map. Another player replied that only trees near the player are affected. [Steam](https://steamcommunity.com/app/1149460/discussions/0/3764480479612840838/) This is player observation, not a confirmed rule.
- **Repair becomes the game.** Some players object to rebuilding after storms, while others answer that stone solves it. [Steam](https://steamcommunity.com/app/1149460/discussions/0/3195865512461027198)

**Interpretation:** Plan storage for every cut, burnt and fallen tree from the start. Wind must act on the whole forest by the same rule, including where nobody is standing, or players will feel hunted and the busiest routes will go bare. Give fire a tunable growth limit and retest it in the densest forest. The counterexample is the regrowth machine: it suits science fiction and avoids slow growth, but it would undercut a world where seedlings show time passing.

## Evidence limits

Patch notes were read through Steam's news feed. The Icarus wiki could not be read. Storm counts come from one community site. Player threads show that a problem was experienced, not how common it is. No official storm radius, falling-tree damage, wood yield or felling-talent numbers were found.
