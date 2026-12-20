# Open Legend interaction-design handbook

A practical standard for deciding what the player sees, how controls behave and how React implements them. This is not an aesthetic replacement, a gallery to copy, or a claim that the current game passes every rule.

**Research updated:** October 4, 2026. **Runtime coverage updated:** October 8, 2026. **Original runtime evidence baseline:** `0382be76648879cf8a8397ad6c3534b4431916f5` on `Macrofold/OpenLegend/main`. The handbook integrates UI source/specification inspection, authoritative design and engineering guidance, pinned company code, game examples and player feedback. Exact source dates, revisions and access limits live in one [research ledger](research.md). The research baseline does not establish running-game or usability acceptance; implementation evidence is linked below.

## Game interfaces and the whole-interface redesign

The October 3 [game interface atlas](games/README.md) adds actual locally embedded screenshots, control/interaction walkthroughs, original player feedback and Open Legend applications. It includes a detailed BG3 study and RPG, survival, simulation and multiplayer comparisons. The [single research ledger](research.md#game-interface-screenshot-atlas) remains the source index; per-game dossiers hold detailed image evidence rather than a second handbook.

Mike's original request covers every interface, with inventory as an example. The initial inventory/task/chat work was too narrow. The atlas contains 98 distinct digital screenshots across 12 games, plus one excluded photograph, and [nine original layout proposals](wireframes/README.md). The [coverage map](interface-coverage.md) now connects the implemented whole-interface candidate to 63 current surface groups, preserving all 58 groups in the October 4 audit at `f39cec4` and five later integrated groups. Game references, original proposals and implementation checks are separate evidence. The [pinned inventory source audit](current-interface-audit.md) remains historical evidence for the earlier diagnosis.

The [feature specification](../projects/game-interaction-redesign-feature-spec.md) and [technical design](../projects/game-interaction-redesign-tech-design.md) govern the full interface: world/HUD/targeting, Character/actions, possessions/crafting, conversation/history, entry/settings/recovery, invention/editors and operations/diagnostics. The candidate now implements the wider presentation and interaction changes: a focused play HUD and Game menu, contextual subject selection and Character sections, distinct Journal readers, retained conversation context, scoped settings/checkpoints, and clearer creator and operations workspaces. Ordinary play starts from context; meaningful creator/settings decisions retain appropriate structured editing. Existing inventory, hearing, camera, work, authoring, permissions and save mechanisms remain their semantic owners. The [current runtime mapping](interface-coverage.md#current-runtime-candidate) identifies changed, reused and conditional areas without describing every retained control as newly built.

The [verification report](../verification/game-interaction-redesign.md) separates controlled production-component/App observations from selected native App/server/PostgreSQL journeys and records exact source revisions, failures and limits. Bounded native inventory/camp, care completion, alternate-world, creator recovery and checkpoint-return results are present. Earlier shared-storage capture failures remain recorded alongside the inspected denied-container image and bounded native conservation evidence. The [October 15 continuation](../verification/ui-completion-2026-10-14.md#reused-evidence-and-remaining-experience-scope) identifies the later passing cases and unchanged evidence reused for each journey. Required merge readiness follows the current checks; a later pass does not erase a failed run or establish a performance repair.

The complete J01–J48 acceptance scope remains with [UIUX08–UIUX18](../maintainers/ui-ux.md#uiux08). The later continuation records specific passing recovery, barter, outing, Known places, Time and completed-task observations with their source and reuse limits. Remaining work includes the accepted saved [Pause game when hidden choice](../maintainers/ui-ux.md#uiux14), [uncoached integrated play](../maintainers/ui-ux.md#uiux11), and [broader text/viewport, non-drag, real operating-system IME and assistive-device qualification](../maintainers/ui-ux.md#uiux18). Those requirements retain their original completion criteria. Supplied NPC decisions do not establish generated conversation, and the implemented alternate-world example does not establish arbitrary-world support.

The [implementation gallery](runtime/README.md) contains **74 annotated capture records (73 distinct image hashes)** of the actual App and focused production components. Each identifies its source, controlled or native data, viewport and limits. These images are separate from the 98 external digital game screenshots and nine original design proposals.

**Contract review: October 14, 2026.** The foundation hardening reconciles [inventory continuity](inventory.md), [draft cleanup](chat-and-invention.md#composer-contract), [private detail reads](react.md#effects-asynchronous-work-and-mutations), and [pause, focus and return](world-interaction.md#pause-focus-and-return). These are current contracts; the [foundation tracker](../maintainers/foundation-review-todos.md) records implementation and still-open verification. The dated research evidence below is not a new usability certification.

## Selected follow-on workflow design

The October 14 [inventory, crafting and building feature specification](../projects/inventory-crafting-building-workflows-feature-spec.md) and [technical design](../projects/inventory-crafting-building-workflows-tech-design.md) propose additions to the delivered PW04/activity/shelter foundations: a finite player crafting list, explicit equipment destinations and clearer placement/correction workflows. [ICB01–ICB07](../maintainers/inventory-crafting-building-workflows.md) owns the detailed implementation breakdown; [proposed limits](../limits/inventory-crafting-building-workflows.md) records the narrow scope. This is a new design, not delivered behavior, a replacement handbook or closure of existing UIUX/PW04/SH qualification. The missing current Rust screenshot sequence remains a separate research limitation.

## Start here, not everywhere

Every UI/UX or frontend task loads the short [essential rules](../../.agents/rules/ui-ux.md), then only relevant chapter sections. A spacing correction does not require trading or the research ledger; an inventory search change normally needs Controls, Inventory and relevant React sections. Reuse already-loaded current guidance.

| Decision                                                                                                | Chapter                                             |
| ------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Player-facing wording, perspective, labels, warnings, events and generated text                         | [Player-facing language](player-facing-language.md) |
| Information, hierarchy, size, spacing and arrangement                                                   | [Foundations and layout](foundations.md)            |
| Input choice, accordion/tab/modal, coherent searchable choices                                          | [Controls and overlays](controls.md)                |
| Finding, inspecting, equipping, comparing, moving and trading objects                                   | [Inventory and trading](inventory.md)               |
| World/camera navigation without accidental actions or obstruction                                       | [World interaction](world-interaction.md)           |
| Conversations, drafts, AI work, correction and inventions                                               | [Chat and invention](chat-and-invention.md)         |
| Search, notices, settings, persistence, saves and recovery                                              | [System feedback](system-feedback.md)               |
| Component composition, state, events and accessibility                                                  | [React implementation](react.md)                    |
| Interaction/geometry checks and current-surface coverage                                                | [Verification](verification.md)                     |
| Authoritative guidance, company code, games, player reports and applicability limits; optional research | [Research and exemplar ledger](research.md)         |

## Authority and interpretation

**Rules** are prospective guardrails for in-scope work, not automatic fixes to existing violations. **Starting values** are identified tuning proposals, not scientific optima, accessibility certifications or new runtime caps. **Future patterns** describe a capability when separately selected for implementation; advanced trading/loadouts are not implied to exist.

The [UI brief](../ui-design-brief.md) owns accepted presentation/interaction behavior; the [production guide](../../apps/client/src/design-system/README.md) records implementation and explicit adaptations. [World presentation](../world-presentation.md), [spatial world](../spatial-world.md), [save/load](../save-and-load.md), [timed UI](../timed-ui.md), [hearing](../hearing-and-speech.md), [narration](../narration-and-conversations.md) and engine/authority owners retain their semantics. This handbook owns cross-cutting decision methods, not competing copies of those contracts.

Preserve the current 4px spacing system, 336px ordinary and 504px wide panel adaptations with deliberate workspace expansion, 32px compact close/new controls, plain text tooltips, primary-action treatment, camera meanings and restrained in-world chat statuses unless explicitly revisited. Preferred touch dimensions do not silently replace approved desktop layouts; current dimensions likewise do not establish accessibility. Test and record gaps.

When guidance conflicts, retain the explicit current requirement, identify the conflict and propose a deliberate correction in its owner. Never relax a requirement to excuse a defect. Root privacy, authority, spending and [development save policy](../../AGENTS.md#development-save-policy) are not tunable UX preferences.

## Quantitative guidance without false precision

Use measurable fit, target size, decision-information coverage, task completion and state transitions. Do not justify designs with a universal golden ratio, seven-item limit, three-click rule or unsupported player-preference claim. A company's checklist is not automatically a standard; separate normative accessibility criteria, product conventions and our own proposals.

[UX tuning](../limits/ui-ux.md) records starting values and tradeoffs. Existing implemented/historical values remain in [interface limits](../limits/interface.md), [object limits](../limits/objects.md) and feature owners. A 1,000-item fixture is not an inventory cap; eight visible popup rows do not limit the searchable catalogue. The local-feedback target and a field web metric such as INP measure different things.

## One maintained set of principles

Integrate accepted findings and corrections into the owning topic chapter and add their evidence to the research ledger. Do not create revision-specific handbooks or research supplements that readers must reconcile. Preserve useful sources, stable anchors, qualifications and decision rationale when consolidating; keep significant change history in the repository changelog rather than interleaving superseded instructions with current rules.

The handbook combines task-first decisions, coherent control alternatives, semantic reuse, preserved working context and behavior verification. Searchable pickers and comboboxes have distinct legitimate contracts; disabled explanations remain reachable; child popups dismiss before their modal parent; utility styling preserves accessibility colors. Composition, persistence and agent confidence require explicit behavior, privacy and evidence rather than wholesale adoption of vendor checklists. The [principle-to-evidence map](research.md#principle-to-evidence-map) connects these decisions to their sources.

Root/client guidance routes to one short core; details and research remain conditional. Guidance alone does not authorize vendor library/skill, runtime behavior, camera binding, dimension, save format or permission changes. The [UI/UX follow-through tracker](../maintainers/ui-ux.md) distinguishes implemented changes, bounded checks and remaining native/input/experience qualification; subsystem trackers still own their implementation and acceptance.

## Designed application follow-ons

**Item and building workflows, October 14, 2026:** the [feature specification](../projects/item-and-building-workflows-feature-spec.md) and [technical design](../projects/item-and-building-workflows-tech-design.md) define connected exact-item review, safe equipment replacement, finite manufacturing lists and supported shelter placement/correction beyond delivered PW04/PW11/SH foundations. The dedicated [IWB01–IWB07 maintainer tracker](../maintainers/item-and-building-workflows.md) owns tasks and dependencies; [its limits inventory](../limits/item-and-building-workflows.md) owns proposed scope and operation bounds.

The design is prepared, not implemented. It applies existing interaction principles without replacing this handbook or closing broader UIUX, inventory, shelter or ND07/ND13 acceptance. Missing current Rust footage remains a research limitation, not proof of an Open Legend defect or a prerequisite for designing these additions.
