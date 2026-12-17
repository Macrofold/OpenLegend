# Finding a way through a changing world

| Status      | Current progress                                                                                                                                                              | Last updated |
| ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Bundled travel, remembered plots and directions are implemented experimentally. [Coverage and limits](../../projects/ground-navigation-tech-design.md#implementation-status). | 2026-12-14   |

A trader can save time by taking the road instead of cutting through the woods. On the way back she sees that falling rocks have narrowed the pass. She can slip through on foot. Her neighbor with a wide load may have to go around. If she mentions the bend in the road to him, he can plan with the layout she saw. Neither knows that someone has since cleared it.

This is the behavior specification for **ground travel**. It covers players, NPCs and other ground movers within their abilities. A character plans from what they know, chooses according to what matters on this trip and moves through the world as it actually is. The distinction makes roads worth building, warnings worth giving and exploration worth doing.

## Reading the specification

| When you need to know …                                                                                                    | Read                                       |
| -------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| How a click, held direction, errand or trip to a known place starts, how fast a traveler moves and when to offer a choice  | [Travel and route choices](travel.md)      |
| What one map plot reveals, which version a traveler remembers, what happens across a boundary and when old versions can go | [Remembered geography](geography.md)       |
| What sharing a place in speech gives each listener, including mistakes, interruptions and the conversation record          | [Giving directions](directions.md)         |
| Why these rules, what compromises they allow and what would justify a different choice                                     | [Alternatives and tradeoffs](tradeoffs.md) |

## One journey from start to finish

1. **Choose a purpose.** Give a direction, a permitted point on a surface, a known destination or an authorized activity requiring reach. Preserve the subject, side, purpose, deadline and firm instructions. A suggestion, mention or map selection alone starts nothing.
2. **Find a way.** Direct steering needs no route. For a destination, use public and personally known ground. Equally capable and informed travelers with the same instructions get the same practical options. Show a complete known route, expected game time, consequences, uncertainty and any relevant alternative, or explain why to wait or reconsider.
3. **Travel.** The world determines what each body can do with its size, mobility, condition and equipment. Apply actual support, speed, contact and effects as the journey unfolds. A route grants neither sight nor interaction.
4. **Recognize the outcome.** Distinguish waiting, cancellation, interruption, an unsuccessful search, arrival and completion of the activity. A failed trip can leave a goal intact. Only actual travel, elapsed world time, evidence acquired and actions taken count.

## Scope and decisions

| Scope                           | Decision and status                                                 | What demonstrates it                                                                                                                                                                                                        |
| ------------------------------- | ------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Travel on varied ground         | Implemented in part. Qualification open.                            | A longer road wins on time, a shortcut still wins when appropriate, and both WASD and destination travel change pace at the same boundary. The player can stop or take over during planning.                                |
| Changing geography              | Structural changes implemented. Scale and tuning need comparison.   | A builder, a returning visitor and an uninformed traveler take different plausible paths. A local edit preserves unrelated journeys. Saving and returning preserves their differences.                                      |
| Personal choices and directions | Implemented in part. Qualification open.                            | The same traveler can choose differently under urgency. A second traveler can act on a brief warning or an outdated description. A bystander who missed the relevant words gains nothing.                                   |
| Technical design                | [Design complete](../../projects/ground-navigation-tech-design.md). | All three stages have implementation steps and isolated checks for route quality, local updates, latency and retained geography.                                                                                            |
| Playability                     | **Open for evaluation.** No blocking product question.              | Can players tell why they took a detour, anticipate what speaking will share and change course without fighting the controls? Compare the selected plot size, terrain contrast and response to short clicks in actual play. |
| Later scope                     | Deferred until a concrete journey needs it.                         | Deliberately false cartography, finer partial maps, long-distance road networks, more simultaneous tradeoffs and special group logistics are [separate choices](tradeoffs.md).                                              |

Existing [ground movement](../../spatial-world.md#movement), [steering and click playback](../../projects/unreal-engine-5-migration-movement.md#ground-click-movement), [observed structures](../../projects/navigation-around-built-structures-tech-design.md) and [walking into reach](../../projects/walk-to-interact-feature-spec.md) supply part of this experience. This target supersedes speculative first steps for destinations, unconditional straight-line preference and reliance on personal construction observations alone for remembered routes. It leaves direct steering, physical safety, permission and deliberate interaction intact. It adds no new ability to swim, fly, open a gate, operate a caravan or discover a secret just by asking for a path.

## Maintained records

- [SW05 and SW07 delivery and acceptance](../../maintainers/spatial-world.md#sw05--ground-navigation-and-scoped-route-discovery) · [Unreal movement](../../maintainers/unreal-engine-5-migration.md) · [Interaction approaches](../../maintainers/action-capabilities.md#ac046--walking-into-reach)
- [Travel and knowledge limits](../../limits/spatial.md#sp10) · [Bundled travel choices](../../worlds/base/navigation.md#ground-travel-and-map-sharing) · [Clock](../../worlds/base/time.md#clock-and-fallback-horizon)
- [Movement input](../../projects/player-movement-input-tech-design.md) · [Occupancy](../../projects/ground-movement-conflicts-tech-design.md) · [Travel with other people](../goals-and-intentions/cooperation.md#company-travel-and-guidance) · [Speech](../../projects/speech-and-social-perception-feature-spec.md) · [Observation and memory](../noticing-and-remembering/README.md)
