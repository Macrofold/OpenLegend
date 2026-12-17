# Research, design and documentation

Use readers to establish facts that could change a decision. The coordinator owns the proposal, tradeoffs and final wording. Use the [task map](../swarming.md#task-map) to choose the current phase.

## One question or small correction

Follow the specific claim to its authoritative sentence or trace one call to the rule that decides it. A spelling fix needs the surrounding sentence. An explanation authorizes no edits. Even after “swarm it,” stay solo when one lookup settles the question.

If two decisions conflict, trace [their history](#git-history-and-past-decisions). If several systems could produce the symptom, switch to [diagnosis](engineering.md#unexplained-bugs-and-regressions).

## Codebase walkthrough or impact inventory

Trace one ordinary path forward from intent to effect. Give a reader the reverse search from the shared operation to other callers. For an inventory transfer, look beyond the open panel to NPCs, creator tools and recovery after interruption.

Ask for each entry point, proof it is reachable, data read or changed and the relevant symbols. Join both traces at the validation and mutation owners. Separate active paths from dormant code and proposals. Explain the visible behavior first and name any gaps. Stay solo for a local helper. Split by runtime if each has many independent consumers.

## Git history and past decisions

For conflicting records, pin the repository, refs and question. One reader traces implementation through renames, squashes and reversals. Another follows specifications, approvals, rejections, tracker IDs and later verification. Ask for dated commits or sections and what superseded them. One known diff needs no helper. Add a reader for divergent ancestry only when it matters.

Check today's caller. Reconstruct what Developer decided, what shipped and what was demonstrated. Ask about unresolved consequential choices. Keep history research read-only. In [Batch 06](../../../docs/maintainers/parallel-batch-06-rivals-and-contested-ground.md), five work IDs survived consolidation into one assignment.

## Technical research and vendor comparisons

Define the decision and what would reverse it. Can a tool inspect the packaged Unreal player on the development Mac or only the editor? One reader checks official support, platforms, operations, rights and limits. Another looks for measured results and failures from experienced teams that shipped comparable systems. The coordinator checks installed versions, existing alternatives and the consequences of keeping the current setup.

Require direct sources, dates or versions, conditions, counterevidence and any gap requiring a trial. Trace repeated claims to the original. Verify decisive passages. For several substantial options, assign one per reader under the same questions. Stay solo for a single documented fact. Research alone authorizes no trials, purchases or account changes.

## Game research and comparative dossiers

For one substantial game, split direct evidence of a player journey from developer accounts, release changes and player complaints. Keep editions and mods distinct. Ask for choices, costs, feedback and consequences with sources. A complaint suggests a case to investigate. It cannot establish prevalence or cause.

Trace the equivalent Open Legend journey, including NPC knowledge and what persists on return. Test the lesson against a counterexample. For several games, complete one comparison first, then assign whole titles. Stay solo for one clear mechanic. Preserve title-level evidence and [learning IDs](../../../docs/feature-documentation.md#designs-originating-in-cross-game-learning). Adoption is a separate design decision.

## Large collections of notes and evidence

Use a search or count for exact matches. For interpretive work, classify a sample including an ambiguous case. Define observation, inference, duplicate and unknown. Give two readers disjoint sets of whole sessions under that rubric. Keep related attempts and follow-ups together and private data in its permitted location.

Request record IDs, categories, short paraphrases, exceptions and unread material. Reconcile disagreements before expanding. Add readers only when checking returns takes less work than rereading the input. Check representative and unusual records, remove duplicates and report denominators. Ten notes about a failed sign-in might describe one incident.

## Resume a large project or reconcile handoffs

Read the current progress section and actual changes. Identify authorized scope, last verified outcome, active jobs, outstanding spending and remaining acceptance. Reuse evidence that still applies. A handoff alone never calls for repeating setup or a paid attempt.

If substantial reports conflict, have one reader compare code with the recorded revision and another match claimed checks to required journeys. Ask what each available output establishes and what changed. Keep live processes, budget and conflicting plans with the coordinator. Resume at the first unfinished dependency in the authorized mode. Follow [project resync](../documentation.md#project-resync-during-development) where applicable.

## Priorities and a roadmap

For a choice between projects, assign one reader unfinished player experiences and evidence of likely value. Give another readiness, blockers, costs and active work. Use existing IDs to recognize duplicate proposals. A continuation of chosen work usually needs neither reader.

Follow [prioritization](../../skills/openlegend-prioritize/SKILL.md), including the gameplay repertoire check when applicable. Trace serious options from entry through meaningful choice to consequence. Compare setup, waiting and operating costs with a simpler alternative. Add a specialist only for a risk that could change the ordering. Explain the ranking, prerequisites and what would reverse it.

## Parallel project plans and standalone prompts

Propose complete outcomes. Ask one reader to challenge the split at the intended revisions. Could each assignment deliver, integrate and verify its promise if the other branches never arrived? Require a path or commit for each missing prerequisite or competing owner.

Group work that shares unresolved decisions. File overlap alone may be manageable across separate branches. For a wide portfolio, divide prerequisite checks by project family and check cross-family dependencies yourself. Follow the [planning skill](../../skills/create-parallel-tasks/SKILL.md) for unavailable inputs. Reuse unchanged prompts solo. Deliver the requested prompts without launching projects, creating branches or spending their budgets.

## Feature specifications

Identify the beneficiary, desired capability and fixed decisions. Give one reader the nearest working journey, including permissions, data and visible feedback. Have the other reconstruct the hardest failure and recovery cases from existing limits, rejections and missing evidence. For a shared shelter, trace ordinary entry and what happens if an invitation expires while someone is away.

Ask for evidence and open questions. Write one [specification](../../skills/openlegend-design/SKILL.md#feature-spec-or-technical-design-requests) covering ordinary use, refusal, cancellation, return and observable acceptance. Resolve consequential choices with Developer before dependent design. Carry those decisions into any technical design. Handle narrow revisions solo. Add a reader only for a distinct unknown such as creator access.

## Gameplay systems, progression and balance

Walk through the proposed experience. Ask a reader for the strongest ordinary alternative from the same starting conditions. Compare actions, travel, world time, resources, information, failure costs and payoff. Include what a competent player can skip.

For a recipe, compare learning it and making the item with acquiring the finished item directly. Check [knowledge](../../../docs/knowledge.md), ingredient access and actual use under the chosen world's rules. Seeing a place need not teach its recipe. Add a reader for a distinct population such as NPCs with different access. Handle simple calculations solo. Decide tuning and restrictions here and identify what still requires human play evidence.

## UX flows and player-facing language

For several entry points, assign one reader the player's decision and permitted information at each step. Ask the other to check keyboard input, focus, long content, cancellation and reconnect. Request states, reusable controls and likely misunderstandings.

For an offer, distinguish selection, waiting, withdrawal and settlement. Show who has committed what if inventory changes. Write one flow and vocabulary under [UI guidance](../ui-ux.md) and [player language](../player-facing-language.md). Distinguish unavailable from empty. Handle one label solo. Split a large vocabulary inventory by source and investigate platforms separately only where behavior differs. Design alone authorizes no UI changes.

## Architecture and technical design

Trace one end-to-end example. Ask one reader where validation and dependent writes occur and another who can read or restore the result. Request symbols, order, stored identities and a counterexample. Skip investigation of paths already verified against this revision. With one uncertain fact, verify it yourself or delegate that fact while investigating another part. Keep the design here.

For a lost reply, trace the server receipt and duplicate-effect protection yourself. Give [Operations](../../../apps/client/src/ui/checkpoint-operation.ts) and Unreal to separate readers if both need investigation.

> Trace one pending request in the [Unreal session](../../../apps/unreal/Source/OpenLegend/Private/Net/OpenLegendSession.cpp). What identity survives reopening the panel, reconnect, account change and exit? Can a late reply clear a replacement? Return symbols and gaps against the [recovery contract](../../../docs/projects/unreal-gameplay-requests-tech-design.md). Read only. No services, spending, redesign or delegation.

Add another reader only for a separate risk such as retained history growth. Compare alternatives against the same cases. Decide authority, [engine and world boundaries](../../../docs/engine-and-world-boundaries.md), privacy, lifecycle, failure and cost together. Check the design against the feature spec. A design-only request ends before implementation.

## Challenge a proposed design

Give a fresh reader the proposal, scenario and assumption most likely to fail. Ask for the shortest reachable counterexample, what the proposal predicts, what the contract requires and the first divergence. If none, ask which cases they examined.

Could a cached view disclose information after permission changes? Could an NPC act on an unknown fact? Verify the path, then amend the proposal, identify missing evidence or dismiss the concern with reasons. Review small settled changes yourself. Add another reader for an unrelated risk such as unbounded work. Revisit only affected conclusions.

## Documentation and tracker reconciliation

For several records, have one reader trace accepted requirements to code and evidence. Have another trace delivered behavior back to missing or stale documentation, limits, terminology, status and navigation. Ask for paths, IDs, dependencies and proposed dispositions. A closed implementation can still need playtesting. Handle one known owner solo.

For an [exhaustive audit](../../skills/full-documentation-review/SKILL.md), inventory the scope first. Give each document family one reader covering both directions. Track ranges read, omissions, reconciliation and verification separately. A summary cannot replace required reading. Check shared contracts, coverage, disputed statuses and inbound links yourself. Update canonical owners when authorized. Findings-only work ends with discrepancies.

## Instructions and agent workflows

For a consequential rule, trace its current owner and the requested change. Ask one reader to compare old and proposed wording on a matching request and a near miss. Which files load? What must happen? Could a rule grant extra authority, stop too soon or conflict with another workflow?

When routing changes, follow [guidance maintenance](../../skills/openlegend-guidance/SKILL.md) to inspect actual fresh-session reads and decisions, including a new file and a package start. Predictions and link checks cannot establish compliance. Split inspections by runtime only for distinct loading behavior. Keep one policy across adapters. Edit local wording solo.
