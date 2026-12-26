# Managed forests in games: Eco, Medieval Dynasty, Bellwright, Manor Lords and Banished

Scope: how five games handle felling, regrowth, NPC foresters and social limits on cutting. Researched December 25, 2026.

This is topic research for the natural-resource and destructible-environment design. It does not start or replace the queued Eco dossier, G161.

**Reading the evidence.** "Documented" means the developer's own notes or replies. "Community" means players or fan sites reading game files. "Opinion" is a player's view. The Eco, Medieval Dynasty, Banished and Manor Lords wikis refused automated reading, so several rules rest on Steam discussions. Search excerpts are labelled.

## Eco

**Felling and debris.** In update 14.2 (October 8), trees were changed to [fall towards the side first hit, where they previously fell away from the feller](https://steamcommunity.com/app/382310/allnews/). A falling tree can hurt someone, logs barely roll, and visible cuts now show progress on the trunk. Hotfix 14.2.1 fixed trees vanishing when hit again mid-fall, which could leave logs others could not collect.

**Regrowth.** Growth runs in real hours. A player reading the 2021 files listed [birch and cedar at 120 hours, redwood 144, oak 168 and old-growth redwood 720](https://steamcommunity.com/app/382310/discussions/0/5015307809845203499). A wiki search excerpt gives 96 hours for birch, so values changed or differ by source. In 2024 a developer confirmed [one server setting that scales growth](https://steamcommunity.com/app/382310/discussions/0/1753527228527434531). Another developer reply says [trees update their visible size slowly on purpose, because frequent updates would hurt performance](https://devtrackers.gg/eco/p/904baca1-tree-growing). A search excerpt of the wiki, describing Beta 7.2.3, says trees return naturally only if stumps and pulp are cleared, and not where a whole area was stripped. That rule was not confirmed for version 14.

**Supply and planting.** In the same 2021 thread, one player says busy servers do run out of trees. Another replies that one person rotating five or six orchards can supply about 50 people. Both are opinions.

**Laws.** Update 14.3 lets laws [check the species of a chopped tree and select all trees at once](https://steamcommunity.com/app/382310/allnews/). It also fixed picking up logs being counted as chopping.

**A real server story.** One player [bought land claims to protect a jungle that newcomers were stripping, cleared other people's stumps and debris, and replanted](https://www.crystallinegreen.com/?p=1629). Palms were full height after three days. Then the other players voted for a road district that ran through the reserve and overrode the claims. Most players then left for a new world.

**Destruction.** Update 14.3 (December 8) added structural integrity. The published defaults are:

| Rule | Default |
| --- | --- |
| Natural rock and cave ceilings can fall | On |
| Warning before unsupported rock falls | 10 seconds of cracking |
| Buildings need support | Off; informational for existing worlds |
| Warning before a failing building falls, if enabled | 3,600 seconds |
| Blocks recovered whole after a collapse | 75% |
| Material recoverable from wrecked blocks | 50% |

Wood spans further and stone carries more. Overlays show load paths, and the game warns before a change would cause a collapse.

## Medieval Dynasty

**The player's rule.** Leave the stump and the tree returns after two years; dig it out and it is gone for good. This is [reported consistently by players](https://steamcommunity.com/app/1129580/discussions/0/3453716776422598418) and in a [January 2025 guide](https://www.gamepressure.com/newsroom/do-trees-regrow-in-medieval-dynasty-2025/z47823). In the first thread a player believed loose sticks grew into trees, and a developer had to answer that they do not. The "Plant a Tree" update of June 26, 2025 added planting. A search excerpt of its official notes says seedlings mature after four seasons and stumps regrow after eight, which matches the two-year figure.

**NPC work is invented.** Village lumberjacks [do not remove trees; the answer was marked correct by a developer](https://steamcommunity.com/app/1129580/discussions/0/5034464604307918922/) (February 2022). In an early thread, [a worker swung at trees but no wood arrived](https://steamcommunity.com/app/1129580/discussions/0/2838914020276800341), and watching him gave no clue why.

## Bellwright

**Before May 2024,** trees that gave logs [were gone forever, and only saplings and young trees came back](https://steamcommunity.com/app/1812450/discussions/0/4329726860281079926). The same player reported that ore did not return. A preview update that month added a Forester building.

**Now,** a worker grows seeds into saplings and plants them. A fan site reading game files from build 2026-06-11 lists [16 growing slots and 41 minutes 40 seconds per sapling, and says felled trees do not return by themselves](https://pindrop.gg/bellwright/key-items/tree-sapling).

**Player accounts.** Foresters [replant where a tree was cut, not on open ground](https://steamcommunity.com/app/1812450/discussions/0/4345492306197008018). One player says two foresters quickly restored a village stripped of trees; another says three produced almost nothing. A third [tried skill levels, priorities and stump removal without learning why one forest recovered and an identical one did not](https://steamcommunity.com/app/1812450/discussions/0/4424310458752790324) (August 2024).

## Manor Lords and Banished

**Manor Lords** (early access, 2024 discussions). Loggers and foresters are separate households with work areas. Players report [about three years before planted trees can be cut, no planting in winter, and two forester families failing to keep up with one logging family](https://steamcommunity.com/app/1363080/discussions/0/4355620303679011287). Advice conflicts: some rotate three zones, others remove limits and let workers roam. Another thread says a balanced setup [takes a year or two to settle](https://steamcommunity.com/app/1363080/discussions/0/4344366047674974327/). A guide confirms the [March to October working season](https://beebom.com/manor-lords-forester-hut/).

**Banished.** One lodge both plants and cuts, and either task can be switched off. In 2014 players argued over [why eight foresters cut far less than one crew ordered to clear an area](https://steamcommunity.com/app/242920/discussions/0/540734423778623226). In 2023 experienced players said they [start by planting only, until the wood is full, then cut](https://steamcommunity.com/app/242920/discussions/0/6363075944123941857). They also place gatherers beside foresters because food plants grow under trees. Exact growth time was not found.

## Comparison

| Game | Felled tree returns | Planting | NPC labour | Social limit |
| --- | --- | --- | --- | --- |
| Eco | Excerpt: only if cleared and not stripped | Players | None found | Laws and land claims |
| Medieval Dynasty | From the stump, two years | Since June 2025 | Simulated output only | None found |
| Bellwright | No, except young trees | NPC forester | Physical | None found |
| Manor Lords | Planted, about three years | NPC forester | Physical | None found |
| Banished | Planted | NPC forester | Physical | None found |

## Interpretation

These are proposals for the design team, not findings.

1. **Let a living stump be visible.** Games disagree about whether a stump helps or blocks regrowth. Show shoots on a live stump and rot on a dead one.
2. **Make NPC cutting real and explain idle workers.** Medieval Dynasty avoids bare hills by inventing logs, which conflicts with NPCs living by the same rules. Physical workers can fail, so an idle woodcutter should be able to say why: no saplings, frozen ground, or no mature trees within reach.
3. **Ship cutting and tending together.** Bellwright had to add foresters later. Cutting outruns growth in every delayed-growth game here, so a woodcutter's default should include leaving seed trees and replanting.
4. **Define the act a rule covers.** Felling, collecting logs, clearing stumps and taking dead wood should be distinct, so a village rule never punishes someone for tidying up.
5. **Expect protection to collide with public need.** The jungle road is the best social story found. It needed claims, a shared decision and people who stayed.
6. **Warn before collapse.** Cracks and a short delay let people understand and escape.

## Evidence limits

No game was played for this study. Growth figures from 2021 to 2024 may have changed. Reddit was unavailable, so player opinion leans towards Steam.
