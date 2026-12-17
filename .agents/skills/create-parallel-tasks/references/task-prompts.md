# Write standalone implementation prompts

Use this reference when turning selected work into instructions the owner can copy into separate AI chats. Prompts should be specific about outcomes and references, economical about repeated design text, and free of additional development policy.

## Prepare each prompt

Read the selected task definition and the design sections it depends on. Check that the definitions cover the complete requested work, including user-facing behavior, relevant failure cases and integration. Bolster missing detail in the appropriate design within the user's authorized scope. For questions requiring input from Developer, follow [the root question rule](../../../../AGENTS.md#resolve-developer-questions-before-dependent-work): finish independent preparation, then ask before completing dependent designs or prompts. Do not use a confident prompt or a design-only assignment to conceal the unanswered prerequisite.

Include the following, tailoring length to the actual task:

- **A plain-language assignment:** explain what becomes possible or reliable, then identify the matching task IDs. A task number or internal code name alone is not an explanation.
- **Specific work:** name included deliverables, important decisions, constraints and exclusions. Group related work in the order it should be approached. Do not transcribe entire specs when an exact section is sufficient.
- **An ordered reading map:** repository-relative paths and headings for the relevant design, implementation brief, canonical behavior, source entrypoints, limits and maintainer requirements. Explain why a less obvious reference matters. Avoid giant reading lists or sending every worker through unrelated projects.
- **Start readiness and genuine blockers:** apply [unfinished-prerequisite planning](../../openlegend-prioritize/SKILL.md#plan-around-unfinished-prerequisites) and the [blocker-only prerequisite format](#make-open-prerequisites-a-start-decision) below. Put the start decision and any required waits inside each affected prompt, not only in a shared preamble. Never make a worker find another chat to obtain its specification.
- **Completion meaning:** describe the real integrated result and important negative cases. Reference the design's complete acceptance and current `AGENTS.md` rather than imposing a new test-writing or command-running routine.
- **Synchronized documentation:** name the canonical docs and all overlapping maintainer entries. Require the changes to those records that the existing documentation policy calls for: completed scope, still-open scope, changed behavior/decisions, dependencies and actual verification limits.

Use relative paths inside the copyable prompt so it works in the recipient's checkout. Verify paths and headings. If a file must be present on the starting branch, say so; check the planning files' actual Git status when the user is preparing new branches. Explain to the owner if uncommitted planning files would be absent from new worktrees. Do not silently commit, branch or create tasks merely to write the prompts.

Each prompt must stand alone: it cannot depend on an earlier prompt, this conversation, a shared preamble the owner may omit, or another agent's message. Shared documentation is appropriate because each prompt references it explicitly. If a new copyable prompt is requested after the project changes, reconcile it against current source and accepted decisions rather than replaying old assignment text.

## Make Open prerequisites a start decision

The owner uses **Open prerequisites** to decide whether earlier work must be supplied before launching this assignment. Keep it a short list of required work outside this batch that is unfinished or not confirmed available on the intended base. Even if a dependency affects only a later step, it must be available before launch so the agent can finish without a stop/resume handoff.

- Start each prompt with **Start readiness: Ready** or **Wait before starting**, followed by the concrete reason. Ready means the entire assignment can be completed from its starting base; do not use **Partial start only** for parallel assignments.
- Each prerequisite names the earlier task and required deliverable, its current implementation/merge status and evidence/reference, and what part of completion needs it. Every listed prerequisite is a reason to wait before starting. If none qualifies, write **Open prerequisites: None.**
- Exclude already available work, decisions already made by Developer, work this assignment will implement itself, optional enhancements and broader unfinished quality/scale work that blocks none of this assignment. Put useful reuse guidance in implementation details and necessary evidence qualifications in the design/acceptance references, outside this list.
- Refresh facts when revising prompts. Distinguish unfinished implementation from completed work awaiting merge/supply; do not tell the owner to wait for a task whose required result is already present. A supplied alternative base can satisfy availability there without implying a merge into `main`.

A dependency on another assignment in the same batch is an allocation defect, not an acceptable prerequisite entry. Apply [independent completion](planning.md#divide-the-work-so-agents-can-act-independently): combine connected work or place dependent work in a later batch before publishing the prompts. Naming an intermediate delivery, asking the owner to transfer it, or explaining a cycle does not fix the defect. Keep dependency history in the owning design/tracker rather than the quick start-decision list.

## Name a new branch in each prompt

For an edit-authorized standalone assignment, tell the recipient to **create and switch to a new branch** and give its exact name. Use a concise, change-specific `codex/<descriptive-name>` by default. Honor Developer's branch instructions. If he specifies a branch to work on, name that branch. If he asks for read-only work or prohibits branch creation, omit the creation step. A specified **base** identifies the starting revision and can still be the base of a new work branch.

Give independent new branches different names. Check known branches and earlier allocations to avoid reusing an existing task branch. Replace placeholders before publishing the prompt.

The worker selects and refreshes the development base under `AGENTS.md` before creating the branch and beginning implementation. Do not assume pending prerequisites are already present in that base. This branch instruction does not authorize the planning agent to create branches now, or grant the worker pushing, merging, shared-history rewriting or task coordination. Explicit read-only/no-branch instructions remain controlling.

## Keep workflow with AGENTS.md

A short instruction to follow `AGENTS.md` and applicable repository guidance is sufficient. Add only actual task requirements and user-specified constraints. Do not manufacture a separate operating contract for the workers.

In particular, generated prompts must not:

- Tell tasks to contact, message, coordinate with, monitor, wait for replies/results from or report to other AI tasks. Shared message files, branch polling and owner-mediated exchanges of partial implementations are not workarounds. Settle boundaries and group dependent implementation in the plan before launch.
- Tell agents to write unit/integration/browser tests, prescribe coverage quotas or blanket test suites, or prohibit tests that current repository rules require. Define needed evidence; test authoring and execution follow `AGENTS.md` and its verification policy.
- Invent mandatory commits, worktrees, rebases, cherry-picks, merge authority, push behavior, integration leadership or cross-task status reporting. Include the specifically requested new-branch instruction above; other Git workflow stays with `AGENTS.md` and explicit user instructions.
- Create spending permission, numeric budget splits, model choices, retry rules, timing deadlines or approval rituals from a previous run. Preserve relevant explicit constraints and refer to current policy for the rest. Splitting work never multiplies an existing shared allowance.
- Claim that a planning request has approved execution, override a “do not implement” instruction, or make a document's status an excuse to ignore the user's actual authorization. Match the requested mode: draft an implementation instruction when asked for one, but do not execute it yourself.
- Add a new ritual for progress, review, testing or handoff merely because it sounds thorough. Include necessary deliverables and known requirements, not generic workflow boilerplate that duplicates or may conflict with `AGENTS.md`.

Do not copy a previous task set's branches, named characters, provider ports, project codes, capacity assumptions or budget allocation. Refer to a specific character or tool only when it is part of the current requested behavior or necessary existing evidence; it must not become a permanent skill default.

## Adaptable prompt shape

The following is a drafting aid, not literal text to output with placeholders. Use as much detail as the task needs; the design documents carry full contracts.

```text
Implement [plain-language outcome and the specific scoped work]. Follow AGENTS.md and the applicable repository guidance.

After selecting and refreshing the development base under AGENTS.md, create and switch to the new branch [exact descriptive branch name for this assignment].

Start readiness: [Ready / Wait before starting, with evidence of full-assignment readiness or the prerequisite to supply before launch.]

Open prerequisites:
- [Only required earlier work outside this batch that must be supplied before launch; include task/reference, current implementation/merge evidence and why completion needs it. Say None when there are none.]

Scope and intended result:
- [Current problem and the exact behavior to deliver, followed by task IDs.]
- [Important boundary, accepted decision, included integration and explicit exclusion.]

Read these references:
- [Exact design path and sections: what they specify.]
- [Relevant canonical behavior/source entrypoints: why they matter.]
- [Implementation tracker and acceptance sections.]

Implementation details to preserve:
- [Consequential contracts or easily missed requirements; reference full definitions.]
- [Available prerequisite, interface and this assignment's responsibility.]

Complete [observable integrated result] and the acceptance in [precise reference], including [meaningful failure cases]. Verification and whether to author tests follow AGENTS.md and its referenced policy.

Keep documentation synchronized as this work is delivered: update [named canonical docs, world rules and limits as applicable], [this assignment's tracker] and the overlapping requirements in [specific other maintainer paths/IDs]. Mark only the scope whose exit criteria are actually satisfied; retain broader incomplete work and unverified acceptance. Do not mark planning or partial delivery as runtime completion.
```

If the requested deliverable is findings or design, state the actual deliverable and stopping point. For a read-only task, also remove the sample branch-creation and documentation-edit instructions.

## Final quality check

Verify the requested number and focus, explaining any justified shortfall under the selection rules; check readable descriptions, real references, complete task definitions and coherent combined outcome. A task can span categories, and multiple tasks can share a category. Any capacity figures must match the user's request and disclose assumptions.

Read every prompt as an agent with only the target repository. Can it identify the desired behavior, scope, confirmed and open prerequisites, the branch to use when applicable, design decisions, completion criteria and documentation obligations? Apply the independent-completion check: could this agent finish every requirement if no sibling agent ever starts? Check that Open prerequisites contains only earlier external work needed before launch, and that available work, this task's own deliverables and nonblocking qualifications appear elsewhere. Regroup any same-batch dependency; remove unsupported assumptions and instructions requiring communication or intermediate handoffs. Check specifically for stale grants to spend, write tests, merge branches or orchestrate other agents from copied prompts.

Present one clearly labeled copyable block per assignment, with a short allocation/dependency explanation for the owner where useful. Do not create chats, dispatch work or start runtime implementation unless separately requested. Report genuine readiness gaps plainly; a polished prompt does not resolve them.
