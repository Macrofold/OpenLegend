# Player pursuits and the NPC casebook

Research/design review, December 11, 2026. Repository baseline: [`Macrofold/OpenLegend`, `codex/npc-cognition-design`, `979ce295`](https://github.com/Macrofold/OpenLegend/tree/979ce295f038a1da14b3f2908ce48f06d67e3e3b). This review concerns what an encounter lets someone enjoy and what evidence would establish that experience. It does not certify new gameplay or model behavior.

## What was already there

The starting [casebook](../../docs/features/npc-behavior/README.md) contains **256 distinct cases in 13 chapters**, with stable, deliberately nonconsecutive IDs through S340. There are 53 Level 1, 95 Level 2 and 108 Level 3 cases. The levels describe the minimum NPC behavior required, not emotional importance, difficulty or audience size. The [ten existing player pursuits](../../docs/research/player-motivations/README.md) already distinguish exploration, roleplay, companionship, building, craft/trade, challenge, organizing, power, experimentation and collection. Preserve those P01–P10 IDs and deepen their evidence instead of making a competing taxonomy.

The review read every case's premise, choice and desired aftermath, the authoring principles, five comparison profiles, connected play-throughs, study lessons, evidence index, production-input audit and current case map. The broader catalogue and historical reading is described in the accompanying research. This is not a claim to have reread every line of engine code, every catalogue entry or every private model transcript.

| Existing coverage | What it already gives the player | Where more coverage would add a different experience |
| --- | --- | --- |
| P01 Explorer: S26, S42, S99, S101, S103, S106, S120, S303 | Wonder, a useful route, conflicting testimony, remembered places and a discovery that affects others. | A theory that can be wrong; a clue used out of order; discovery shared with a differently skilled partner; a secret whose value changes after publication. |
| P02 Roleplayer: S09, S97, S118, S122, S197, S312, S340 | Refusal, personal loyalties, a life elsewhere, cruelty, sworn promises and incompatible reputations. | A declared personal code tested without a morality meter; leaving a former role; choosing ordinary work; costly repair that changes future conduct without erasing history. |
| P03 Companion seeker: S02–S11, S54, S60, S143–S145, S161, S190 | Quiet company, romance, grief, chosen family, remembered tastes and affection without obedience. | Respect for expertise, attachment through someone else's relationships, a dependable difficult colleague, and reciprocal initiative after the player stops supplying every occasion. |
| P04 Builder: S06, S24, S38, S50, S91, S96, S125, S171 | Habitation, useful public space, recognition of a bridge, changed settlement and shelter with competing interests. | Particular room layouts and styles matter to visitors; a completed home enjoyed without growth pressure; private rooms within a social venue; people making different uses of the same design. |
| P05 Artisan/trader: S62–S84, S159, S170, S176, S191, S193, S205–S238 | Real exchange, personal objects, work competing with obligations, invention, rivals and finite demand. | Maintaining a chosen professional identity; quality versus cost under real customer purposes; referrals and specialization; ethical or exploitative credit; choosing enough prosperity rather than endless expansion. |
| P06 Challenger: S18, S89, S308, S314, S319, S338 | Learning without a helper taking over, personal bests, roles in danger, remembered tactics and earned victory. | Chosen limits respected by allies, skilled noncombat competition, a fair defeat that opens a new relationship, support work recognized after victory and fear after a first real encounter. |
| P07 Organizer: S23, S33, S34, S36, S92, S178, S199, S304–S311 | Childcare enabling participation, music, tradition, collective provision, labor action and imperfect command. | Different paces and reasons for joining, useful spectators, delegation with explicit discretion, handover to another organizer and cooperation without coercive etiquette. |
| P08 Power broker: S177–S188, S196, S315–S329 | Office, corruption, scarcity, sanctuary, succession, civic access, bargains and real losers. | Maintaining a successful institution across changes of keeper; competing constituencies within an allied faction; dependence created through generosity; reform whose implementation differs between officials. |
| P09 Experimenter: S53, S80, S96, S135, S183, S332–S339 | Improvisation, shortcuts, deception, opportunism and consequences beyond a prescribed quest. | Testing a hypothesis without a narrator disclosing it, social routines used as camouflage, a discovered loophole that people can learn about and harmless mischief with an intelligible response. |
| P10 Collector: S42, S79, S82, S129, S159, S333 | Finds, provenance, preserved craftsmanship, songs, affection and theft. | Completing and enjoying a chosen set; authenticity; exchanges between enthusiasts; a collection as a place others use; loans, conflicting claims and voluntary retirement from collecting. |

These are **coverage judgments**, not rankings of what players want. A single strong case can serve several pursuits. Many ordinary greetings, movements and transfers are shared foundations rather than evidence that a particular audience has been served.

## What the testing establishes

### Earlier native encounters

The [native evidence index](../../docs/features/npc-behavior/lab-evidence.md#earlier-native-encounter-studies) records 30 B openings, six N openings and 18 additional conditions compared across two models: 108 historical positions. The published reconciliation classified 56 as assessable, 26 partly assessable and 26 unobserved. **Assessable does not mean good behavior.** Seven additional already-started/already-finished work cases did not establish who chose to begin the work.

Positive examples include actual evasion after a confirmed hit, one bandit accepting a concession and allowing departure, and a successful four-berry handover. Other encounters recorded a proposed intervention without a confirmed rescue, a gift without an observed recipient response, or grief expressed without a completed walk. The detailed [lessons](../../docs/features/npc-behavior/lessons.md) and original reports preserve those distinctions. These old observations do not establish present production reliability.

### Controlled decision studies

The [215-case study](../../docs/verification/cognition-lab/2026/authored-npc-decisions.md) used 476 positions and supplied context and physical options. One frozen configuration passed all positions in its stated earlier response contract. The later plausible-input assessment combined 468 initial passes with repaired positions; it was not another untouched 476/476 sample. Sixty-eight of its 540 replies selected multiple physical actions, which the current one-action response contract would reject.

The [current one-action panel](../../docs/verification/cognition-lab/2026/multiple-physical-requests.md#full-current-casebook) covered 217 cases, 480 positions and 544 usable replies. Its first full round had **467 passes and 13 partials**. Targeted setup/menu revisions resolved twelve partials, yielding a combined assessment of **479/480**. Keep that original full-round denominator, the repairs and the changed inputs visible. A passing reply is not an executed transfer, journey or remembered event.

S191 illustrates why the desired visible difference must be justified. Once one sack covered only one day, all five missed-shipment replies requested two sacks, but most stocked conditions also did. Buying ahead could be sensible in both. This supports a grounded response to a supplied need, while reliable differentiation by shipment news remains unshown. The solution is a discriminating situation and matched controls, not requiring every NPC to choose the reviewer's preferred quantity.

### Getting the information into the game

The [input-production audit](../../docs/features/npc-behavior/input-audit/README.md#would-this-decision-arise-in-play) classified the earlier 476 positions as 73 direct, 295 conditional and 108 requiring revised input. Those are judgments about how the opportunity would arise, not behavioral pass rates. Of 64 follow-ups, 42 repeated the previous physical menu verbatim. A person can discuss a newly available option while the menu still prevents acting on it.

The resulting design priority is to connect an ordinary cue, personally acquired evidence, relevant memory, feasible choice, actual effect and later observation. New cases must identify this path. The controlled Lab can study an interesting decision before all its native mechanics exist, provided supplied context is labeled. It cannot stand in for ordinary discovery, execution, long-term continuity or human enjoyment.

## Choosing additions without repeating the casebook

Keep a candidate when it changes the **player's desired accomplishment**, the **NPC's actual decision**, or the **consequence someone can use or notice**. A new occupation, gift or setting alone is insufficient.

| Tempting duplicate | Reuse instead | A distinct question worth adding |
| --- | --- | --- |
| An NPC praises a new bridge. | S96 already follows actual use and abandoned redundant work. | A built place attracts two incompatible uses, and the owner can reshape it without an obligatory dispute. |
| Another companion remembers favorite food. | S144 and S260 already supply personally meaningful food and a familiar order. | A companion initiates an activity from evidence of the player's preference, while allowing the player to want something different today. |
| A teacher completes a beginner's project. | S18 already asks whether help removes the learner's pleasure. | An ally respects a specifically chosen challenge or self-sufficient run even when they could make it easy. |
| An enemy betrays a criminal crew. | S333/S334 already contain recruitment, profit, betrayal and physical proceeds. | A disguise succeeds through a known work routine, or a criminal begins refusing one kind of job while former allies keep operating. |
| Another lord accepts a bribe. | S289 and S322–S324 already cover profitable abuse and limited influence. | A beneficial institution survives a dishonest successor because people retain means to hold the office to its bargain. |
| A rare collectible is sentimentally valuable. | S79/S159 already distinguish craft and personal history from price. | A collector completes a set, lends part of it, discovers a forgery or negotiates with someone who values its continuing use elsewhere. |

An early solution is allowed to end a case. A well-run inn, honest exchange, safe journey or settled reform can stay successful. Conflict earns its place through incompatible purposes or a person choosing harm, not through a requirement that every success collapse. Fear, envy, greed, pride and affection can coexist; none is a universal response to poverty or a single trait label.

## How to evaluate the player experience later

Use the existing [CE05](../../docs/maintainers/character-experience.md#ce05--integrated-character-quality-and-complete-cost-qualification) and [player-journey plan](../../docs/projects/first-playable-playtest-plan.md#step-4--observe-distinct-player-journeys). The following are design questions for that work, not an additional mandatory test programme:

1. Let the participant choose a pursuit in ordinary play. Observe what they try before explaining which encounter they should find.
2. Ask what they expected the NPC to know and do. Separate an unclear affordance, unsupported action, missing knowledge, coherent refusal and failed cognition.
3. Follow a chosen action into its world effect. Can the player use the resulting room, item, relationship, permission, route or institution?
4. On a later visit, ask what changed and why they think it changed. If the change mattered only in a hidden trace, the promised experience remains unobserved.
5. Ask whether they wanted to stay, return, try a different pursuit or stop satisfied. More minutes played does not identify which of those happened.

Include deliberate contrasts: a collector who values completion versus one who preserves use; a builder seeking solitude versus a host; an organizer versus a casual guest; a player seeking difficult mastery versus one seeking spectacle; a benevolent ruler versus a calculating one. They can be the same person on different occasions. Avoid telling participants that a particular refusal, attachment or moral choice is the desirable result.

The outstanding study-input and native qualification work stays with its existing owners. Writing further scenarios neither schedules paid experiments nor makes every imagined mechanic an implementation prerequisite.
