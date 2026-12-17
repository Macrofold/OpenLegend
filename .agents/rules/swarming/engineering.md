# Engineering, review and delivery

Use the [task map](../swarming.md#task-map) for the current phase. Follow [implementation](../implementation.md) for authorized changes and [review](../../skills/openlegend-review/SKILL.md) for review scope. A findings-only request ends with findings and gaps. It permits no edits or branch operations.

For each PR or branch, **verify the base and head commit IDs before assigning reviewers**. Include both IDs in every review brief.

## Localized fixes and dependency updates

When the failing example, owner and correction are clear, follow the real caller through the fix, dependent updates and relevant success and failure checks yourself. Many imports or generated files rarely justify multiple writers. For an unknown cause, switch to [diagnosis](#unexplained-bugs-and-regressions). Even one changed line can warrant review if it controls access, spending or irreversible effects.

For dependencies, keep version choice, manifest and single lockfile together. Give a reader substantial platform compatibility research while you inspect local callers. Split repairs only after the supported APIs and version are settled.

## Unexplained bugs and regressions

Identify one real incident. Pin the revision, environment, request or event, expected result, symptom and earliest reliable time. Keep reproduction and the timeline here. Give each reader a competing explanation and ask what would disprove it.

If a character stops moving, one reader checks which input reached the connection. Another checks admission and simulation for that request. Follow publication to the player's view yourself. Compare last correct and first wrong events, including setup errors and clock uncertainty. Missing logs prove little. Add storage or rendering only for a separate gap. Isolate the earliest divergence. For an authorized fix, assign one owner and recheck the original path. Preserve intermittent failures.

## NPC decisions and missing behavior

For an NPC who seems to forget or ignore something, define observable success and plausible alternatives. Use the same character, state, time and attempt. One reader traces perception, knowledge and submitted choices. Another traces the reply through selection, admission, action, memory and reconsideration. Use only permitted evidence.

Check opportunity, scheduling, budget and priorities yourself. Distinguish refusal, missing choice, transport failure and rejected action. Handle an isolated cause solo. For [behavior experiments](../../skills/openlegend-behavior-debugging/SKILL.md), change one factor against a matched baseline. Remove any forced intervention and check ordinary behavior and a counterexample. Split [ready trials](experiments.md#independent-experiments-and-sweeps) separately.

## A feature across engine, server and clients

Settle the mutation owner, world rule, permitted views, wire examples, cancellation and errors first. Keep shared protocol, generated files and server integration here. Make the common prerequisite usable before dispatch. If both Unreal gameplay and a retained web tool need substantial changes, assign them separately against the same examples. Use one helper if only one client can proceed independently.

> Implement the agreed offer states in [Unreal panel]. Preserve the draft when the same owner reconnects. If a field is missing, stop the dependent work and report it to me. Check expiration in [isolated session]. Return changed paths, observations and outstanding checks. Leave shared files, server, web tools and Git to me. No spending, suites or delegation.

Check for duplicated authority and world vocabulary copied into generic code. Exercise success, refusal and stale responses through the combined system.

## Independent features in an approved batch

Verify scope, starting revision and prerequisites for each outcome. For [three independent features](../../../docs/projects/parallel-batches.md#launching-batches-0709-together), keep the most interconnected one here and give each of the others one implementer. For two, use one helper. Regroup features that need each other's unfinished decisions.

Specify a playable result, exclusive files and environment per assignment. Reserve shared schema, startup definitions, generated outputs and integration order for one owner. A plan assuming separate branches may be unsafe in one checkout. Expand by ready outcome as review capacity permits. Verify each result, then the combined opening, shared data and interactions. Report gaps separately.

## Refactors and platform ports

Inventory the old behavior and complete a difficult caller first. Give a helper another caller family with before and after examples covering failure, lifetime and ownership. For a platform port, preserve request identity and cancellation while allowing different focus controls. Require a mapping, evidence per caller and any missing capability.

Use tools for mechanical renames. Expand by independent family after the example works. If multiple callers expose one missing behavior, repair the shared API centrally and revise the example. Check registrations, stale examples and removed paths against the [development compatibility policy](../../../AGENTS.md#development-save-policy).

## Simulation changes that must survive interruption

Keep a timed transition, reservations, dependent updates and cancellation with one implementer. Ask a reader to reconstruct legal sequences from callers and saved state. For crafting, compare completion, interruption after work starts and restoration immediately before an effect.

Check what is consumed once, what stays available, time, randomness, pending results, events and observer updates at each [continuation boundary](../../../docs/save-and-load.md#continuation-and-identity). Final inventory alone can hide duplicate events. Handle simple instantaneous changes solo. Add another reader only for a separate activity that could invalidate shared preconditions.

## Authoring characters, events and world content

Keep the premise, relationships, chronology and world rules here. For a missing possession, agree who owns it, where it is and who knows what. Assign the setting and discoverable clues separately from authoring the people once IDs, locations and facts are stable.

Ask for authored definitions, dependencies and how each fact becomes discoverable. Keep private knowledge scoped and world content out of generic engine code. Avoid scripting a desired reaction into a biography. Keep intertwined conversations together. Split distinct places or incidents, then reconcile names, language, possessions and access. Check the [playable situation](../../../docs/production-workflows/characters-and-play.md) and an alternative choice.

## Code review across several risks

Give reviewers the same base, head, working changes and intended behavior. Use one read-only reviewer per substantial independent risk.

1. **Authority and privacy.** Compare an allowed operation with a denied one. Who may request, approve and observe each outcome?
2. **Correctness over time.** Follow cancellation, late completion, reconnect and restoration for lost state, duplicate effects or stale results.
3. **Cost and ownership.** Count repeated work at callers. What grows with players or history? Does another path bypass a shared rule?

Substitute interaction, accessibility or state preservation when more relevant. Use one for a narrow risk, zero for routine self-review. Split very large branches by journey if risk reviews would duplicate the scan. Require location, reachable trigger, impact, counterevidence and smallest correction, or coverage and limits. Inspect the whole diff and validate findings yourself.

## Permission and privacy review

Ask one reviewer to trace an authorized action through its committed effect. Have another check what a different observer can see or do before, during and after access changes. Use scoped evidence without distributing raw private data.

Trace where authority is checked when work outlives its request. Could permission change between preparing a private view and publishing it? Establish that the event actually happened before crediting nondisclosure. Reconcile by actor, operation and time. Use one reader for one uncertain path. Add a reader for a separate channel such as delayed provider input or a restored snapshot. Keep any authorized fix with the semantic owner.

## One pull request through review and fixes

Give a fresh reader the riskiest disputed behavior while you compare comments with the code at the pinned head. Reproduce where permitted. Distinguish still present, fixed, invalid, out of scope and missing evidence. Use zero for a known routine correction or [separate risks](#code-review-across-several-risks) for a broad review.

For authorized fixes, group duplicates by cause. Assign one owner per fix. Recheck against the original failure and affected consumers. If the head moves, inspect the intervening commits and recheck affected findings. Finish when agreed issues and checks are settled. Reopen only for changed assumptions, new risks or an explicit request. Posting, resolving remote threads, pushing and merging need separate authority.

## Many pull requests or branches

Review an in-scope parent patch once before dependent changes. If the shared base is outside scope, pin it and examine how each PR uses it. Separate duplicates and stacked branches from independent diffs.

You can assign one reviewer per substantial independent PR while you check common contracts and dependencies. Group small related patches. Add specialist reviewers only for distinct risks that warrant another pass.

Track base, head, evidence, unresolved issues and dependents per PR. Combine common findings while identifying every affected consumer. Findings-only stops there. For authorized fixes, correct shared causes once and recheck affected descendants. Serialize Git operations.

## Commit, rebase, merge or release handoff

Use one operator for the index, worktree changes, conflict resolution, commits and authorized publication. Confirm destination, actual source contents and staged, unstaged and untracked changes. Follow [Rebase](../../skills/openlegend-rebase/SKILL.md) for ref selection and shared checkouts.

For large histories, a reader can compare incoming commits to current contracts while you inspect destination overlap. Pin commits and finish that reading before changing the checkout. Stop active writers first. An uncertain reconciliation stops everyone.

Inspect the resulting patch and affected behavior under [rebase verification](../verification.md#rebase-verification). Confirm ref, commit, destination and remaining edits. A local handoff grants no publication authority.

## Starting worlds and development data recovery

Identify the target, active writers, selected opening, current format and what must survive. Keep replacement with one operator under the [development save policy](../../../AGENTS.md#development-save-policy). Do not migrate obsolete progress.

When combining substantial histories, assign two read-only inventories, one per side. Require scenarios, characters, locations, resources, prerequisites, exclusions and authored origins. Follow [starting-world reconciliation](../../../docs/save-and-load.md#starting-world-content-reconciliation) for saved content. Preserve privacy and distinguish previous play from authored state.

Resolve duplicate or contradictory placements centrally. Preserve the useful union in the initializer and keep custom scenarios distinct. Save, reopen and confirm each expected prerequisite. Report retained, replaced, lost or unresolved content.
