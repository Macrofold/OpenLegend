# Slotbound — making luck into an army

**G193 · Research checked December 2, 2026.** Full-game desk research and a critical reading of Mike's supplied video/transcript; no firsthand play, code audit or private financial verification. Research informs Open Legend without adopting a genre, engine, art source or commercial offer. [Scoped research record](../research-progress-slotbound-2026-12-02.md).

## Identity and player promise

Slotbound is Optima Arch's single-player roguelite autobattler, released on Steam on November 12, 2026; the launch announcement falls on November 13 in UTC/Korea. The free Steam demo is a separate app, released July 10. The paid game lists Windows/macOS; the earlier itch playtest offered Windows/Linux, which does not establish a current Linux release. The US launch offer was $8.99 against a $9.99 list price. [S01] [S02] [S03]

**The recognizable promise:** spin a 3×3 machine, turn matching symbols into soldiers, and shape the resulting army before it fights. The attraction is not a new genre from nothing: it combines the familiar anticipation of slots with army construction and roguelite combinations. Kim identifies CloverPit as the starting inspiration. His particular twist makes the random outcome visible as something the player owns and can improve. [S01] [S04]

The AI story concerns production. The demo explicitly discloses prepared AI-assisted assets and says it does not generate new player-facing content during play. Its success therefore supplies no evidence for live-model NPC quality, response time or operating economics. [S02]

## Playing, building and returning

The player prepares a force, resolves an automatic battle, takes rewards and chooses how to strengthen the next attempt. Spinning spends the run's gold; matching lines summon units. Keep useful bodies, absorb others into survivors, choose promotion branches, position the army and combine items, Cores and unit properties. The developer describes modifying symbols/paylines and adapting to the result rather than receiving complete control over it. [S05] [S06]

| Layer | What changes the decision |
| --- | --- |
| Units and promotions | A weak body can remain useful as material for another unit. More bodies and one stronger specialist are competing uses of a result. |
| Items and Cores | Improvements can affect the economy, the machine or the army; assess what the current build needs rather than treating every reward as interchangeable power. |
| Random stats and imprints | Two units of the same class can support different combinations. The store's Prism jackpot is an exceptional outcome, not the ordinary supply of agency. |
| Waves and bosses | Preparation is tested against escalating opposition. Surviving a wave gives the next spending/combination decision. |
| Persistent progression | Unlocks and upgrade currency can broaden later attempts. A failed army is not a permanent settlement; learned combinations can survive a lost run. |

This is a mechanics outline, with detailed run/reset boundaries and worked situations being verified before finalization. [S01] [S05] [S06]

There is no evidenced character biography simulator, conversation system, romance, explorable open world, construction economy or cooperative multiplayer. Units are combat roles rather than independently motivated people. Fantasy factions and combat imagery frame tactical stories; the inspected sources do not establish a substantial authored mythology or narrative campaign. Do not invent lore to fill an RPG template.

## Why people wanted it, and why some stopped

**Interpretation:** the emotional appeal is turning an uncertain gift into a plan that feels like one's own. A spin gives anticipation; a new body makes the payoff concrete; absorption and combinations make even ordinary results potentially useful; the next battle reveals whether the plan worked. A spectator can understand the initial transformation while an interested player sees room to discover better combinations.

This explains a plausible fit between hook, demonstration and replay. It does not identify a measured cause of sales. Low purchase friction, the free demo, genre demand, creator exposure and the actual quality of the game are competing or complementary explanations. No channel-level attribution or representative retention study was located.

The counterexample is crucial: a player who repeatedly receives no useful units cannot exercise the advertised strategy. Steam's accessible English **Most Helpful (Week)** pages contain both praise for influenceable variables and criticism that the tools for controlling luck themselves require luck. Selected reviewers also describe uneven controls and unclear information. These are qualitative accounts, not an estimate of how often a problem occurs. [S07] [S08]

| Source / play context | What the account adds |
| --- | --- |
| Alexandrosse, InsertCoins.press, 7/10; prelaunch demo | Enjoyed immediate feedback and decisions that influence randomness; notes runs can fail before useful rescue options appear. Its release-delay wording identifies a prelaunch evaluation, not a review of every later patch. [S09] |
| Slotbound.net, uncredited fan review, updated November 29 | A self-described campaign play account; useful as an informal perspective, with weaker author/provenance assurance than a named editorial review. [S10] |
| Akott, Steam, November 29 | Praises content for the price and combinations beyond a relatively short campaign. [S07] |
| Druzz, Steam, November 28 | Finds it approachable but challenging, with variables and combinations worth exploring. [S07] |
| Kodiak, Steam, November 28 | Reports repeated attempts without satisfying control over luck. [S07] |
| Junius Jakob Fridfinnsson, Steam, November 26 | Describes extreme RNG swings and inconsistent mouse/menu behavior. [S08] |
| Geochem and leboit, early itch demo feedback | Enjoyed the combination idea but described inaccessible early upgrades, a stressful preparation timer, crowded units and cumbersome absorption. The developer acknowledged balancing from his own experienced perspective. These are earlier-build observations. [S06] |

English Steam store capture: **91% positive among 665 English reviews**. The demo separately displayed **80% among 820 all-time reviews** and **71% among 123 recent reviews**. Different apps, languages, windows and purchase filters must not be combined into a trend. Neither the selected praise nor anti-AI objections measures the whole audience. [S01] [S02]

A full search for outside-Steam written criticism is still being reconciled; five independent hands-on outlet reviews have not been established. Press repeating the financial/AI story and footage summaries will not be counted as played reviews.

## Production: what AI and purchased art actually changed

Min Kim reports beginning October 17, 2025, using LÖVE/Lua, moving from Copilot to Codex, and generating virtually all code. He describes written agent rules, regression checks and screenshot inspection to catch changes that broke other parts of the game. This is developer testimony, not a repository audit. [S04]

His own demo announcement supplies the more important division of work: he specified behavior, played repeated runs, rebuilt UI, corrected bugs and discarded ideas. AI did not judge whether the result was enjoyable, balanced or understandable. He also says rough visuals entered early because seeing the game helped him judge the experience. This is compatible with using a small complete presentation to evaluate fun, rather than assuming a polished-looking screen proves it. [S11]

The reported art mix was purchased units/icons, generated backgrounds/effects and hand-drawn additions. Most music came from a volunteer met on Reddit; some sound effects used ElevenLabs. LyaSeek unit assets are independently acknowledged in the itch discussion. A “solo” credit therefore does not mean every component was made by one person or that contributed labor has no value. [S04] [S06]

For Open Legend, this reinforces existing reuse guidance. It does not qualify a 2D sprite workflow for a freely viewed 3D world, relax [the selected art direction](../../../../art-direction/decisions.md#current-direction-at-a-glance), or grant rights to redistribute purchased art in a creator library. Keep source rights, editable production and usable integration with their [current Unreal owner](../../../../docs/features/unreal-player/art-and-agent-production.md).

The commercial launch still needed substantive repairs: November 16 moved some progression earlier and rewarded lost runs; November 17 fixed allies oscillating between targets; November 25 fixed attack frequency varying with frame rate. The record supports sustained correction, not a claim that AI caused those bugs or that frequent patches establish good engineering. [S12]

## Demo, distribution and launch sequence

| Date | Evidence and interpretation limit |
| --- | --- |
| July 10, 2026 | Steam demo released. A usable product existed months before the commercial launch. [S02] |
| July 27 | Developer announced 50,000 wishlists and credited demo play, feedback and sharing. [S13] |
| September 27 | 100,000-wishlist milestone; the developer describes videos and international discovery. This is not the launch-day balance. [S14] |
| October 18–November 11 | Developer says the first build review took 13 days and ended in rejection; after fixes/resubmission, another 12 days had elapsed. The planned launch slipped despite submitting over three weeks ahead. Reasons for rejection were not established. [S15] |
| November 12/13 | Commercial launch, depending on time zone. [S01] [S03] |
| November 19 | Developer announced 200,000 copies sold within a week. [S12] |
| November 20 onward | Revenue disclosure and later viral AI coverage made the development story newsworthy. The first-week milestone predates the widely shared November 25 post. Precise incremental sales from that publicity are unknown. [S16] |

The demo acted as a playable explanation, a source of improvement and a distribution surface. An itch commenter reported arriving through a Vietnamese YouTuber; the developer's September post describes videos appearing and people in unexpected countries discussing the game. These demonstrate discovery routes, not their share of purchases. A zero-advertising-spend story would still involve distribution, outreach, community work and Steam exposure. [S06] [S14]

## Commercial result and the video's arithmetic

| Metric and period | Evidence |
| --- | --- |
| Paid copies, launch week | More than 200,000, developer-reported through Steam; not independently audited. [S12] |
| Steam gross, first week | $1,332,409, reported by the developer and reproduced in Inven. This is gross sales, not personal earnings. [S04] |
| Refund/tax-adjusted figure | A secondary transcript/analysis reproduces $1,180,394 before Valve's share and 17,954 refunded units, about 8.5%. The underlying dashboard image was not independently inspected in this pass. [S16] |
| Illustrative developer receipts | $1,180,394 × 70% ≈ $826,276, **conditional** on the reproduced figure and an assumed 30% store share. This is not profit or confirmed cash received; business expenses, income taxes and later adjustments remain. |
| Costs and sustainability | One creator's roughly thirteen months, living costs, bought assets, tools, contributed music and ongoing support. Full cost accounts, net income and long-term sales/retention are unavailable. |

The first-week disclosure is stronger evidence for that window than manufacturing a review-count revenue range. Lifetime revenue and project profit are **not estimable from the reviewed public accounts**. The result supports a major commercial breakthrough for this creator; it supplies no expected return for a different game.

**The video uses the wrong denominator for its “twice the wishlists” comparison.** September's 100,000 is not a verified November launch count. A secondary transcript reports roughly 140,000 at launch, while a later dashboard balance is also unsuitable. Even with an exact launch balance, total first-week sales divided by that balance is a sales-to-wishlist ratio, not the percentage of prelaunch wishlisters who bought. New buyers can arrive without ever wishlisting. [S14] [S16]

## What changes for Open Legend

| Learning | Existing owner and proportional application |
| --- | --- |
| Let the differentiating action explain the promise | [Showcasing](../../../06-marketing/showcasing-the-game.md) already calls for intention, choice and consequence. Use a representative existing interaction in which an invention or NPC response changes what happens later; no new slogan or feature is required. |
| A concise hook can conceal useful depth | [Gameplay priorities](../../../../docs/repertoires/gameplay-priorities.md) already preserves invention, independent people and remembered consequences in the first playable game. Reduce the amount needed to demonstrate those qualities; do not remove them to imitate Slotbound's scope. |
| Uncertainty needs usable responses | Newcomer confusion or long periods without a meaningful action can defeat the promise of emergence. Observe that in the [existing playtest plan](../../../../docs/projects/first-playable-playtest-plan.md), including what the player believes caused the result. This is a test question, not a new universal success guarantee or pity mechanic. |
| AI can shorten implementation while judgment remains scarce | Add one bounded production case to [developer studies](../../ai-game-development/02-developer-case-studies.md). Do not reopen engine choice or replace [current verification policy](../../../../.agents/rules/verification.md#select-checks-for-the-task) with the video's automatic-test prescription. |
| Release readiness includes platform uncertainty | Strengthen the [conditional Steam route](../../indie-launch-commercials/execution-playbook.md#conditional-steam-route) around approval, resubmission and a credible public date; preserve accurate metric definitions. |
| Reuse can support an original experience | Existing art and licensing guidance already covers the principle. No new asset mandate or aesthetic change follows from this case. |

The likely transferable advantage is a recognizable, satisfying consequence made cheap to understand and try. Slotbound's genre, price, development scale, random rewards and absence of live-generation costs are material differences. They prevent using its sales or development duration as Open Legend's forecast.

## Sources and remaining coverage

All sources accessed for this pass in December 2026; dates above identify the events, not just retrieval. Official claims are attributed; review samples are not representative. Mike supplied the full seed transcript; the linked video's page could not be retrieved, so no footage inspection is claimed.

- [S01 — Steam full-game store][S01]: identity, mechanics and language-filtered reception.
- [S02 — Steam demo store][S02]: separate product/date/reception and live-generation disclosure.
- [S03 — Launch package history][S03]: third-party SteamDB price/platform and UTC release snapshot.
- [S04 — Inven interview, November 23][S04]: direct interview, English translation edited after AI assistance; no independent financial or code audit.
- [S05 — Developer's demo announcement][S05]: player decisions and iteration, with firsthand comments.
- [S06 — itch playtest and comments][S06]: early build, asset acknowledgment and newcomer friction.
- [S07 — Steam English helpful-week reviews][S07] and [S08 — negative-only view][S08]: sampled accounts and contrasting preferences; recorded hours are capture-time hours.
- [S09 — InsertCoins.press review][S09]: named reviewer; prelaunch demo scope.
- [S10 — Slotbound.net fan review][S10]: uncredited self-reported play; lower-confidence supporting source.
- [S11 — Developer's AI-workflow demo post][S11]: firsthand division between implementation and judgment.
- [S12 — Official Steam announcements][S12]: dated launch milestones and patches.
- [S13 — 50,000-wishlist announcement][S13]: official indexed announcement.
- [S14 — 100,000-wishlist developer post][S14]: earlier milestone and attributed discovery story.
- [S15 — Developer's delay explanation][S15]: official announcement retrieved through indexed text; not a Valve response.
- [S16 — Dosi transcription/analysis of JoCoding interview][S16]: secondary access to interview and later reported dashboard figures; no original-video inspection.

The final pass will complete the concrete mechanics/reset examples, the outside-Steam review search record, the R15 modding screen, the seed-video policy audit and the R01–R14 coverage map. These are outstanding research sections, not engine implementation tasks.

[S01]: https://store.steampowered.com/app/4459590/Slotbound/
[S02]: https://store.steampowered.com/app/4906570/Slotbound_Demo/
[S03]: https://steamdb.info/sub/1556720/
[S04]: https://www.invenglobal.com/articles/29038/slotbound-sold-200000-copies-made-solo-by-first-time-developer
[S05]: https://www.reddit.com/r/roguelites/comments/1ustv6y/i_spent_8_months_turning_slot_machine_into_a/
[S06]: https://optimaarch.itch.io/slotbound
[S07]: https://steamcommunity.com/app/4459590/reviews/?filterLanguage=english
[S08]: https://steamcommunity.com/app/4459590/negativereviews/
[S09]: https://insertcoins.press/en/articles/slotbound-test
[S10]: https://slotbound.net/review
[S11]: https://www.reddit.com/r/aigamedev/comments/1usuhxn/i_still_cant_code_but_after_8_months_the_steam/
[S12]: https://steamcommunity.com/app/4459590/allnews/
[S13]: https://store.steampowered.com/news/app/4459590/view/683008485012539998?l=english
[S14]: https://www.reddit.com/r/SoloDevelopment/comments/1wr9z8o/my_first_game_just_reached_100k_wishlists_still/
[S15]: https://store.steampowered.com/news/app/4459590/view/697655334569771064?l=english
[S16]: https://dosi.dev/jocoding-slotbound-solo-dev-interview/

