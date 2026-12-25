# Current technical contracts

Use the [architecture map](../architecture.md) to locate an implemented owner; read the affected contract rather than every entry here. Accepted targets remain labeled in their owners. Existing paths remain valid; new independent contracts use `docs/technical/<topic>.md`.

| Mechanism                                 | Owner                                                                                              |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Package authority and world-defined rules | [Engine/world boundaries](../engine-and-world-boundaries.md)                                       |
| Identity and references                   | [Identity](../identity-and-references.md)                                                          |
| Movement, contact and navigation          | [Spatial world](../spatial-world.md)                                                               |
| Weather                                   | [Weather design](../projects/weather-tech-design.md)                                               |
| State continuity and storage validation   | [Save/load](../save-and-load.md)                                                                   |
| Private evidence, memory and attention    | [Memory](../memory-architecture.md), [perception/reactions](../events-perception-and-reactions.md) |
| Character decision preparation            | [Situation-aware context](situation-aware-cognition-context.md)                                    |
| Provider execution and accounting         | [AI providers](../ai-providers.md), [live setup](../live-ai-setup.md)                              |
| Character speech and audio                | [Hearing](../hearing-and-speech.md), [voices](../projects/character-voices-tech-design.md)         |
| Performance                               | [Contract and conditional chapters](../performance.md)                                             |
| Rendering, controls and asset delivery    | [UI/UX](../ui-ux/README.md), [asset workflow](../asset-workflow.md)                                |
| Documentation and development guidance    | [Documentation system](../documentation-system.md), [agent guidance](../../.agents/README.md)      |

For the installed player, use the [Unreal client workflow](../production-workflows/unreal/client.md) and the [Rust session and stream contract](../projects/unreal-engine-5-migration-tech-design.md#ue02--entry-identity-and-the-first-frame).

For changes to metabolism, usable Energy, hunger-related work rates or private body feedback, use the [food and hunger design](food-and-hunger.md).

For changes to personal goals, recall, cooperation, the Journal or handover, use the [goals and intentions design](goals-and-intentions/README.md). It distinguishes the target from installed behavior.

[Verification workers](verification-workers.md) own the development pool, runner, source identity and artifact lifecycle.

[Cognition walkthrough](cognition-walkthrough.md) explains the installed sensing, attention, decision, memory and saving cycles in plain language, including query limits and measured CPU costs.

[Current features](../features/README.md) · [Unfinished work](../maintainers/README.md)
