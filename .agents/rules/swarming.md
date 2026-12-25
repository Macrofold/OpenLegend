# How to swarm in Open Legend

**The chat model coordinates.** Keep the primary design, experiment plan, interpretation, integration, final review and answer here. Delegate substantial independent work to save time or use a cheaper eligible model. Use independent review when required or likely to improve the result.

For “swarm it” or [automatic selection](../../AGENTS.md#load-only-relevant-context), follow these steps and the matching [task](#task-map). The **Start** column counts extra agents working at once. **0** means work here. A job is a command, experiment or render. One agent can run many jobs.

[Research and design](#research-design-and-documentation) · [Engineering and PRs](#engineering-review-and-delivery) · [Verification and experiments](#running-the-game-verification-and-experiments) · [Creative work](#creative-work)

## Choose

1. **Plan the whole request.** Before dispatch, identify shared decisions, dependencies, files and resources. Match each task's current phase to one row. Never add example counts across tasks or phases. Readers can investigate in parallel while you own the design. Before finalizing a substantial proposal, consider whether a [fresh critique](swarming/research-design.md#challenge-a-proposed-design) could materially improve it. Design alone does not authorize implementation. Respect [scope](../../AGENTS.md#task-scope-and-authorization), requests to work solo and decisions reserved for Developer.
2. **Name the result.** “Given [fixed inputs], return [answer] so I can decide [question].” Can the agent finish with the inputs available now? Keep dependent steps, a shared session or a common fix together. Several readers can inspect the same fixed source. Resolve missing prerequisites before dispatch. Use a search or batch runner for mechanical repetition. Keep required independent reviews even when they save no time.
3. **Weigh the handoff.** Skip optional delegation when startup, repeated context, tool use, checking and rework outweigh the benefit. While you trace a player journey, Sol could summarize extensive playtest notes. If Sol already leads, there is no cheaper eligible model. If an explicit swarm request ends up solo, briefly explain why.

### Adjust the count

**Size one team for the work ready now.** You can launch all substantial, clearly independent assignments immediately if slots, resource isolation, budget and your ability to check results allow. If the split is uncertain, try one representative assignment first.

Skip known answers. Combine overlapping investigations and group small cases that need the same context. With limited slots, prioritize the most consequential unknown or longest independent task. Queue the rest and refill slots as they open. Respect explicit counts and limits. Explain any shortfall. Reassess when results overlap, inputs change or the next phase begins.

## Assign

**Model.** Explicitly choose **GPT-6.2 Sol, high reasoning effort** (`gpt-6.2-sol`, `high`) for routine interpretation, summarization, explanation and execution. **Never delegate below GPT-6.2 Sol. Never use Luna.** Reserve stronger models such as GPT-6.3 Astra for unusually difficult independent judgments. **Art is the exception:** [never use a lower model](swarming/creative.md#never-use-a-lower-model-for-art). This floor governs development agents, separate from in-game providers, art tools and models under study.

Use fresh context (`fork_turns="none"` where supported). A full-history fork can inherit the parent settings and prevent overrides. Check actual model, effort and role settings. Never assume automatic selection will use a cheaper model. If you cannot verify an eligible model and effort, work solo where permitted. Report any blocked independent review and leave it open.

**Ownership.** Explain substantial splits in a normal update. Default to read-only. Give each file, job, session and output one writer. Keep shared contracts and files, generated repository outputs, integration and [Git operations](../skills/openlegend-rebase/SKILL.md) with the coordinator. Agents in one checkout see each other's edits. Serialize conflicting work or use authorized [separate checkouts](../../AGENTS.md#reporting-work).

**[Verification](verification.md#select-checks-for-the-task).** Workers run the focused checks you assign. The coordinator owns shared builds, project-wide checks and integrated verification. Reuse valid results. Keep independent checks when required or justified by risk.

**Usage.** Each agent adds context, reasoning and tool work in every round. Delegation can use more [Codex allowance](../../docs/research/agent-workflows/archive/2026/2026-12-16-swarming.md#checks-against-the-success-stories) even when it finishes sooner. Separately, reserve paid jobs against [one shared balance](verification.md#spending), including uncertain commitments. Never retry paid work automatically.

### Write the brief

Make each brief self-contained and **say when to report**. Carry the [handoff requirements](../../AGENTS.md#work-discipline) into delegation, including the current diff and remaining work. Share only relevant, permitted context. Subagents never launch other agents. Use the neutral [blind critique](swarming/creative.md#blind-visual-critique) brief for independent visual judgments.

> Return [specific result] for [decision] in one concise final reply. Alert me sooner if a blocker, finding or dependency could change the team's work. Use [revision, current changes, inputs and instructions]. Own [scope and resources]. Leave [shared work] to me. You may [actions, checks, spending share]. Stop at [completion, missing prerequisite or limit]. Do not delegate. Include [decisive evidence, changes, checks, failures, spending, cleanup and gaps].

## Collect

Continue your own work. Track owners, revisions, status and evidence for batches. Inspect the decisive source, diff, observation or receipt before accepting a result. Resolve disagreements by checking assumptions against the smallest decisive piece of evidence. Reuse a worker for related corrections unless independence requires a fresh view.

If work overlaps unexpectedly, pause the affected assignments and settle ownership. Recheck only results affected by changed inputs. After interruption, account for partial changes, active jobs and charges before reassignment. Stop **all** work for [uncertain Git conflicts](../skills/openlegend-rebase/SKILL.md#conflict-resolution) or [disk exhaustion](../../AGENTS.md#work-discipline).

Account for every assignment, including failures and missing results. Finish outstanding scope where possible. Reread shared changes, integrate once and verify through the actual consumer. Apply [review](../skills/openlegend-review/SKILL.md#required-review), [documentation](documentation.md) and [handoff](../../AGENTS.md#completion-and-handoff--every-task) to the combined result. Release owned resources, report gaps and claim savings only with a valid comparison.

## Task map

**Start** is an example. Choose more, fewer or zero subagents as the task warrants. For unfamiliar work, match the nearest expected result.

**Read only the chapter introduction and the matching section.** From the repository root, substitute the task's exact title and file in this example.

```sh
awk '/^## / {skip = ($0 != "## Feature specifications")} !skip' .agents/rules/swarming/research-design.md
```

| Pattern        | What comes back                                                         |
| -------------- | ----------------------------------------------------------------------- |
| Solo           | A result completed by the coordinator, including routine automation.    |
| Research       | Evidence, sources, counterexamples and gaps.                            |
| Diagnosis      | A cause supported or ruled out and the next distinguishing check.       |
| Review         | A reachable problem with impact and evidence, or the coverage examined. |
| Implementation | A bounded change with checks and integration notes.                     |
| Experiments    | Observations by case, original attempts, failures and costs.            |
| Variants       | Comparable candidates under a common brief with their sources.          |
| Blind critique | Independent observations before seeing prior judgments.                 |

### Research, design and documentation

| Task                                                                                                                       | Start | Pattern  |
| -------------------------------------------------------------------------------------------------------------------------- | ----: | -------- |
| [One question or small correction](swarming/research-design.md#one-question-or-small-correction)                           |     0 | Solo     |
| [Codebase walkthrough or impact inventory](swarming/research-design.md#codebase-walkthrough-or-impact-inventory)           |     1 | Research |
| [Git history and past decisions](swarming/research-design.md#git-history-and-past-decisions)                               |     2 | Research |
| [Technical research and vendor comparisons](swarming/research-design.md#technical-research-and-vendor-comparisons)         |     2 | Research |
| [Game research and comparative dossiers](swarming/research-design.md#game-research-and-comparative-dossiers)               |     2 | Research |
| [Large collections of notes and evidence](swarming/research-design.md#large-collections-of-notes-and-evidence)             |     2 | Research |
| [Resume a large project or reconcile handoffs](swarming/research-design.md#resume-a-large-project-or-reconcile-handoffs)   |     0 | Solo     |
| [Priorities and a roadmap](swarming/research-design.md#priorities-and-a-roadmap)                                           |     2 | Research |
| [Parallel project plans and standalone prompts](swarming/research-design.md#parallel-project-plans-and-standalone-prompts) |     1 | Research |
| [Feature specifications](swarming/research-design.md#feature-specifications)                                               |     2 | Research |
| [Gameplay systems, progression and balance](swarming/research-design.md#gameplay-systems-progression-and-balance)          |     1 | Research |
| [UX flows and player-facing language](swarming/research-design.md#ux-flows-and-player-facing-language)                     |     2 | Research |
| [Architecture and technical design](swarming/research-design.md#architecture-and-technical-design)                         |     2 | Research |
| [Challenge a proposed design](swarming/research-design.md#challenge-a-proposed-design)                                     |     1 | Review   |
| [Documentation and tracker reconciliation](swarming/research-design.md#documentation-and-tracker-reconciliation)           |     2 | Research |
| [Instructions and agent workflows](swarming/research-design.md#instructions-and-agent-workflows)                           |     1 | Review   |

### Engineering, review and delivery

| Task                                                                                                                           |                   Start | Pattern        |
| ------------------------------------------------------------------------------------------------------------------------------ | ----------------------: | -------------- |
| [Localized fixes and dependency updates](swarming/engineering.md#localized-fixes-and-dependency-updates)                       |                       0 | Solo           |
| [Unexplained bugs and regressions](swarming/engineering.md#unexplained-bugs-and-regressions)                                   |                       2 | Diagnosis      |
| [NPC decisions and missing behavior](swarming/engineering.md#npc-decisions-and-missing-behavior)                               |                       2 | Diagnosis      |
| [A feature across engine, server and clients](swarming/engineering.md#a-feature-across-engine-server-and-clients)              | 2 after shared contract | Implementation |
| [Independent features in an approved batch](swarming/engineering.md#independent-features-in-an-approved-batch)                 |        2 for 3 features | Implementation |
| [Refactors and platform ports](swarming/engineering.md#refactors-and-platform-ports)                                           |                       1 | Implementation |
| [Simulation changes that must survive interruption](swarming/engineering.md#simulation-changes-that-must-survive-interruption) |                       1 | Review         |
| [Authoring characters, events and world content](swarming/engineering.md#authoring-characters-events-and-world-content)        |                       1 | Implementation |
| [Code review across several risks](swarming/engineering.md#code-review-across-several-risks)                                   |           3 for 3 risks | Review         |
| [Permission and privacy review](swarming/engineering.md#permission-and-privacy-review)                                         |                       2 | Review         |
| [One pull request through review and fixes](swarming/engineering.md#one-pull-request-through-review-and-fixes)                 |                       1 | Review         |
| [Many pull requests or branches](swarming/engineering.md#many-pull-requests-or-branches)                                       |                       3 | Review         |
| [Commit, rebase, merge or release handoff](swarming/engineering.md#commit-rebase-merge-or-release-handoff)                     |                       0 | Solo           |
| [Starting worlds and development data recovery](swarming/engineering.md#starting-worlds-and-development-data-recovery)         |                       0 | Solo           |

### Running the game, verification and experiments

| Task                                                                                                                                         |                       Start | Pattern        |
| -------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------: | -------------- |
| [Build, launch and sign in](swarming/experiments.md#build-launch-and-sign-in)                                                                |                           0 | Solo           |
| [Play through one connected journey](swarming/experiments.md#play-through-one-connected-journey)                                             |                           0 | Solo           |
| [Independent gameplay scenarios and multiple participants](swarming/experiments.md#independent-gameplay-scenarios-and-multiple-participants) |                           1 | Experiments    |
| [Exploratory play and human feedback](swarming/experiments.md#exploratory-play-and-human-feedback)                                           |                           1 | Research       |
| [Static checks and explicitly authorized tests](swarming/experiments.md#static-checks-and-explicitly-authorized-tests)                       |                           0 | Solo           |
| [Design an experiment](swarming/experiments.md#design-an-experiment)                                                                         |                           0 | Solo           |
| [Independent experiments and sweeps](swarming/experiments.md#independent-experiments-and-sweeps)                                             | 0 or 1 per supervised group | Experiments    |
| [Cognition Lab episodes](swarming/experiments.md#cognition-lab-episodes)                                                                     |                           0 | Experiments    |
| [Model comparisons and qualitative grading](swarming/experiments.md#model-comparisons-and-qualitative-grading)                               |                           2 | Research       |
| [Profiles and end-to-end latency](swarming/experiments.md#profiles-and-end-to-end-latency)                                                   |                           2 | Diagnosis      |
| [Performance changes and matched comparisons](swarming/experiments.md#performance-changes-and-matched-comparisons)                           |             1 for 2 changes | Implementation |
| [Capacity, stress and long-running checks](swarming/experiments.md#capacity-stress-and-long-running-checks)                                  |                           0 | Experiments    |
| [Cloud jobs, failed collection and spending](swarming/experiments.md#cloud-jobs-failed-collection-and-spending)                              |                           2 | Diagnosis      |

### Creative work

| Task                                                                                                                           |                Start | Pattern        |
| ------------------------------------------------------------------------------------------------------------------------------ | -------------------: | -------------- |
| [Art direction and a generation brief](swarming/creative.md#art-direction-and-a-generation-brief)                              |                    0 | Solo           |
| [Source assets and check rights](swarming/creative.md#source-assets-and-check-rights)                                          |                    2 | Research       |
| [Concept directions and visual variants](swarming/creative.md#concept-directions-and-visual-variants)                          |   2 for 3 directions | Variants       |
| [Compare Standard and Higgsfield workflows](swarming/creative.md#compare-standard-and-higgsfield-workflows)                    |                    2 | Variants       |
| [Interface artwork, icons and reusable kits](swarming/creative.md#interface-artwork-icons-and-reusable-kits)                   |                    1 | Implementation |
| [Props, modular structures and state changes](swarming/creative.md#props-modular-structures-and-state-changes)                 |                    1 | Implementation |
| [Generate or refine a 3D creature or object](swarming/creative.md#generate-or-refine-a-3d-creature-or-object)                  |                    0 | Solo           |
| [People, faces, hair and removable wardrobe](swarming/creative.md#people-faces-hair-and-removable-wardrobe)                    |                    0 | Solo           |
| [Body reference grids and sculpt transfer](swarming/creative.md#body-reference-grids-and-sculpt-transfer)                      | 0, then 1 at signoff | Solo           |
| [Animation, retargeting and clip assembly](swarming/creative.md#animation-retargeting-and-clip-assembly)                       |                    0 | Solo           |
| [Scenes, terrain and procedural placement](swarming/creative.md#scenes-terrain-and-procedural-placement)                       |                    1 | Implementation |
| [Materials, lighting and rendering defects](swarming/creative.md#materials-lighting-and-rendering-defects)                     |                    2 | Diagnosis      |
| [Frame animation, sprites and 2D sets](swarming/creative.md#frame-animation-sprites-and-2d-sets)                               |                    0 | Solo           |
| [Sound, music and voice](swarming/creative.md#sound-music-and-voice)                                                           |                    1 | Variants       |
| [Coordinated motion, sound and effects](swarming/creative.md#coordinated-motion-sound-and-effects)                             |                    2 | Implementation |
| [Blind visual critique](swarming/creative.md#blind-visual-critique)                                                            |      1 if applicable | Blind critique |
| [Asset publication, package integration and recovery](swarming/creative.md#asset-publication-package-integration-and-recovery) |                    0 | Solo           |

[Research and project examples](../../docs/research/agent-workflows/archive/2026/2026-12-16-swarming.md) explain the tradeoffs. No optimal team size has been measured here.
