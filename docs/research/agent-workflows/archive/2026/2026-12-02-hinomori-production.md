# Hinomori: lessons from an AI-assisted Unreal production

**Research date: 2026-12-02.** This is a bounded source study, not an adopted production plan or evidence that Open Legend has passed any check. The supplied video concerns **Hinomori**: Clydiie's official game page links the same YouTube URL. [1], [2] Slotbound has a [separate game dossier](../../../../../archive/02-research/game-inspiration/dossiers/slotbound.md). The source is a small single-player action game; Open Legend's selected Unreal client and authoritative Rust server retain their existing boundaries. Combat Fury remains rejected for Open Legend. [1], [2]

## Evidence and useful transfer

The primary account is Mike's supplied `Pasted text(4).txt`, a transcript of [the development video][1]. The video itself was not retrieved or inspected frame by frame; there are no verified timestamps. The official release page corroborates the game's identity, short village–forest–temple route, AI-assisted coding and use of licensed asset packs. It acknowledges bugs and identifies one tested hardware configuration. Neither source supplies an independent performance or productivity study. [2]

The useful result is a concrete account of where integration and evaluation consumed effort. Most general lessons already have Open Legend owners; the distinctive techniques and source limitations belong here rather than in another checklist.

| Creator-reported experience                                                                                                                  | Useful interpretation for Open Legend                                                                                                                                                                                            | Boundary of the evidence                                                                                                                                                 |
| -------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| A skeleton swap initially stretched and twisted the body, although the coding agent reported success. A supplied tutorial helped resolve it. | A demonstrated procedure with known inputs and visible expected output can be better task context than an open-ended request. Prove representative motion and equipment contact before repeating the conversion across a family. | An agent's completion statement did not establish visual correctness. This does not make one skeleton or conversion method universally correct.                          |
| The agent played attacks against a row of enemies and identified when the blade reached them.                                                | A controlled arrangement of targets can expose contact timing and provide candidate animation markers for review.                                                                                                                | The creator praised the result, but supplied no reproducible accuracy measurement. Visible contact alone cannot authorize damage in Open Legend.                         |
| Finishers broke when the victim entered ragdoll too early; special moves and the boss required repeated correction.                          | Judge the connected sequence: entry, contact, reaction, completion or interruption, and return to ordinary control.                                                                                                              | Feature presence and visual spectacle did not establish a coherent action. These examples do not justify adding finishers, QTE rescue, dismemberment or a boss system.   |
| Blockout replacement looked flat; lighting and directed refinement improved it. Forest dressing reportedly reduced performance to 18 FPS.    | Preserve a representative moving route when comparing environment revisions, so visual improvement and frame cost can be assessed together.                                                                                      | The quoted frame rate lacks a controlled workload and breakdown. It cannot establish Open Legend budgets or prove a particular foliage fix.                              |
| The agent guessed sounds, and the creator had to select individual clips; audio remained a weak point.                                       | Identify what the actual worker can evaluate. Keep exact sound selections and listen to the resulting mix in play.                                                                                                               | This describes the capabilities of that setup, not a permanent inability of AI systems to process audio. Filenames and successful playback do not establish suitability. |
| ChatGPT concept sheets helped direct menus; compatible purchased characters made later integration easier.                                   | Concrete visual references and compatible sources can reduce ambiguity and repeated repair.                                                                                                                                      | A concept is not an implemented interface, and the creator's asset licences are not Open Legend's sourcing permissions.                                                  |

## Controlled targets as an authoring technique

The attack-calibration example is more specific than “ask AI to playtest.” It turns an uncertain visual question into a repeated comparison: a known animation, known target positions and observable contact. For an already selected Open Legend action, a small representative arrangement could help a worker identify early or late contact, an incorrect weapon attachment, or a mismatch between the depicted reach and the accepted result. This is an optional production technique, not a new test framework or required permanent arena.

The comparison needs both intended hits and intended misses. A stationary target directly ahead cannot reveal the transcript's later reported failures: duplicate damage or a slam that still hits after a dodge. Representative movement, angle and interruption cases can distinguish a misleading depiction from an incorrect committed outcome. The current action and presentation owners determine the actual rules; a research example must not introduce dodge invulnerability, new hit geometry or another damage owner.

Unreal Notifies can place events along a clip, and Notify States describe a duration. They are useful for presentation timing, but their execution has blending, filtering and scheduling conditions. Montage callbacks distinguish completion from interruption or failure. These mechanisms help explain the observed sequencing problems; they do not transfer world authority to an animation event. [5], [6]

## Match the evidence to the claim

The transcript illustrates why “tested” needs a concrete meaning. Compilation shows that a build succeeds. A rendered moving sequence can show deformation, contact and transition quality. Listening can establish whether the selected sounds communicate the event in the mix. Player observation can reveal whether someone understands and enjoys the result. None substitutes for all the others.

The creator's use of “headless” describes background operation broadly. Unreal's `nullrhi` option specifically removes the rendering interface; that execution cannot demonstrate the picture. An unattended rendered capture is a different operation. This distinction supports the existing verification boundary rather than requiring another automation stack. [7]

The Aura segment is sponsored. Its reported discovery of duplicate boss damage and a misleading slam is useful as a failure example, not independent proof of tool quality. Aura's own documentation describes a source-aware system: it reads project code, probes Play-In-Editor, constructs a harness and requests gameplay decisions from a model. A successful run therefore need not show what an unfamiliar player can infer from ordinary controls and disclosed information. It also does not independently qualify Rust-server authority or multiplayer agreement. [8]

Aura documents accumulating project memory as part of this process. The repository's [prohibition on AI-private memory](../../../../../AGENTS.md#documentation-is-a-maintained-source-of-truth) remains controlling. This study adopts no tool, private knowledge store, paid trial or new workflow. Useful findings and reproduction details belong in shared existing owners.

## Claims that do not generalize

- **Skeleton replacement is one route.** Epic documents exporting retargeted animation sequences and runtime retargeting. Its runtime example evaluates both source and target meshes and keeps the hidden source pose updating. That is a particular runtime tradeoff, not proof that retargeted clips necessarily incur the same cost. The selected assets and actual workload determine the suitable route. [3], [4]
- **C++ only was a workflow choice.** Epic describes complementary C++ and Blueprint strengths and recommends profiling actual bottlenecks. Reviewable text can suit agent changes; that does not make a blanket Blueprint ban a performance conclusion. Open Legend's existing client, content and server ownership remains the relevant boundary. [9]
- **The quoted approximately $1,800 is replacement-cost context.** The creator says this is the full-price total for the listed inputs, while many assets were already owned or bought on sale and model access was subscription-based. It is not audited cash spending for the experiment. The reported period of under two weeks involved intensive work and repeated correction; it is not an estimate for Open Legend's delivery effort.
- **Visual richness does not identify the bottleneck.** Epic notes that card-based foliage and aggregate geometry can produce costly overdraw; Nanite is not an automatic improvement. The transcript's lighting and forest account supports measuring the selected scene, not adopting a sky pack or assuming a renderer setting fixes it. [10]

Epic overview pages retrieved for this study identify themselves as UE 5.9; the cited montage API is version 5.8. They establish the stated mechanisms, not compatibility with every selected project build or permission to change Open Legend's engine version.

## Existing application owners

[Art, animation and agent-led production](../../../../features/unreal-player/art-and-agent-production.md) already owns representative motion, actual wearers, equipment contact, interruption, source permissions and the distinction between a successful export and a qualified release. [Production workflows](../../../../production-workflows/README.md) already connects blockout, editable sources, integration and experience review. [Audio and feedback](../../../../production-workflows/audio-and-feedback.md) owns listening and the relationship among motion, sound and visible feedback. The [Unreal migration tracker](../../../../maintainers/unreal-engine-5-migration.md) retains its delivery and qualification work.

This account supplies source examples for those owners; their existing delivery, permission and verification requirements remain controlling.

## Sources

1. [Clydiie development video][1]. Primary creator account through the supplied transcript; direct video retrieval failed. Specific errors, claimed costs, duration and the sponsored demonstration are attributed to that account.
2. [Hinomori official release page][2]. Confirms identity and link to the video; describes scope, AI/asset provenance, hardware claim and acknowledged bugs. Retrieved 2026-12-02; no playthrough performed.
3. [Epic: Auto Retargeting][3]. Documents exported animation assets and source/target configuration.
4. [Epic: Runtime IK Retargeting][4]. Documents the two-mesh example and hidden-source pose evaluation.
5. [Epic: Animation Notifies][5]. Documents timed events, duration states and execution settings.
6. [Epic: montage callback API, UE 5.8][6]. Distinguishes completion, blend-out and interruption/failure.
7. [Epic: command-line arguments][7]. Defines `nullrhi`; no headless run was executed for this research.
8. [Aura: Autopilot documentation][8]. Vendor account of source/probe access, generated harnesses, learning and memory; not an independent benchmark or Open Legend trial.
9. [Epic: Blueprint versus C++][9]. Explains contextual tradeoffs and profiling guidance.
10. [Epic: Working with Nanite-enabled content][10]. Explains foliage/aggregate overdraw and why improvement must be measured.

[1]: https://www.youtube.com/watch?v=rAht11qJka0
[2]: https://clydiie.itch.io/hinomori
[3]: https://dev.epicgames.com/documentation/unreal-engine/auto-retargeting-in-unreal-engine
[4]: https://dev.epicgames.com/documentation/unreal-engine/runtime-ik-retargeting-in-unreal-engine
[5]: https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-notifies-in-unreal-engine
[6]: https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AnimGraphRuntime/UPlayMontageCallbackProxy?application_version=5.8
[7]: https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-command-line-arguments-reference
[8]: https://www.tryaura.dev/documentation/autopilot/
[9]: https://dev.epicgames.com/documentation/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus
[10]: https://dev.epicgames.com/documentation/unreal-engine/working-with-naniteenabled-content
