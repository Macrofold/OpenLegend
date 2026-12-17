# Running the game, verification and experiments

Use [Verification](../verification.md) for permitted checks, location, spending and evidence, including [managed workers](../verification-workers.md) when required. The coordinator checks all jobs against one budget before launch. A runner can run many jobs with no subagents. A shared world, device or [Lab](#cognition-lab-episodes) can require serial execution regardless of available slots. Use the [task map](../swarming.md#task-map) when the phase changes.

## Build, launch and sign in

One operator owns the build, processes, ports, world, account and cleanup. Reuse compatible components. For a server-only fix, try the installed player against the new server. Trace a failure from build identity through readiness, connection, authentication and world admission before starting another copy.

During a long build, a reader can investigate a separate earlier failure. Ask for the first actionable error, artifact and relevance to this revision. No agent needs to watch progress. Separate builds only when outputs, disk and machine load permit. Confirm executable, packaged inputs, world and session under [Unreal play](../../../docs/production-workflows/unreal/build-and-play.md) and [background isolation](../verification.md#background-unreal-playtests). Leave requested launches running. Close owned verification processes.

## Play through one connected journey

Use one driver when earlier steps create the state later steps must exercise. Make an offer, lose the reply, reconnect, observe settlement and check the same world after restart. Reloading an unrelated save cannot prove continuity.

Record the precondition, controls, visible result and authoritative effect. A delivered click proves input only. Preserve the first divergence and distinguish setup from product failure. Add one reader for substantial independent evidence, such as matching an existing trace to a receipt, without disturbing play. Follow the [live playtest protocol](../../../docs/verification/playtest-protocol.md). Agent observations cannot substitute for participant feedback.

## Independent gameplay scenarios and multiple participants

While you check ordinary entry, another driver can verify cold recovery in a separate disposable world. Assign each complete setup, actions, observations and cleanup. Reuse a compatible build but isolate mutable databases, saves, accounts and browser profiles. Different ports alone cannot isolate cookies.

If one participant's action depends on another's, keep one ordered scenario. A second observer can inspect a permitted view at a fixed point. Confirm the owner's actual effect before checking what others saw. Scale by independent journey or device. Use one driver on a shared desktop or mutable session. Preserve focus and platform isolation. Combine evidence by revision, scenario and observer.

## Exploratory play and human feedback

Specify what a player should be able to discover and the starting conditions. Follow the expected route. Give another driver a different plausible intention, such as seeking help instead of building alone. Avoid disclosing the expected sequence when discoverability is the question. With one session, assign a reader existing observations instead.

Ask where the player hesitated, what was visible, the preceding action and the consequence. Distinguish overlooked choices from unavailable actions. Reproduce known failures solo. For many [playtest notes](research-design.md#large-collections-of-notes-and-evidence), keep sessions intact. Separate agent observations, [participant evidence](../verification.md#select-checks-for-the-task) and interpretation.

## Static checks and explicitly authorized tests

Map each claim to a permitted check. Use a runner for independent commands and reuse valid results. The [pause on automated suites and test authoring](../verification.md#select-checks-for-the-task) applies. “Swarm it” resumes neither. Respect the scope of any explicit request and avoid substitute suites.

Group failures before assigning investigators. A type error and an unrelated configuration problem may need two. Hundreds of failures caused by one missing artifact need one fix owner. Ask for command, revision, inputs, first failure, permitted reproduction and affected coverage. Recheck invalidated results and report omissions. Distinguish setup, compilation, executed tests, native behavior and rendered interaction.

## Design an experiment

The coordinator defines the decision, control, intervention, competing explanation and observation that separates them. Specify the real consumer, preconditions, matched inputs, order, repetitions, stopping rule and meaning of negative or inconclusive results. Distinguish a requested measurement from a required pass.

To test a memory's effect on a reply, first confirm the memory reached the submitted request. Before a costly run, one reader can look for differences unrelated to the intervention or ways both versions could bypass the intended path. Resolve these risks and set cases, resources, budget and interpretation rules before execution. Planning ends here unless [execution](../../../docs/performance/measurement.md#planning-comparisons) is authorized.

## Independent experiments and sweeps

Use zero extra agents for a uniform sweep. In a mixed set of ten cases, the runner might handle six routine replays. If the other four need two kinds of supervision, give two operators two related cases each. If every case needs substantial independent supervision, one per case can work. With three free agent slots, start at most three supervised assignments and refill as they finish. Keep matched cases together and serialize [restores on one Lab](#cognition-lab-episodes).

> Run only [case IDs] from [fixed plan] on [assigned environment]. Verify [revision, actual input, precondition]. Perform [steps] in [order] until [stop]. Return [measurements and units], deviations, failures, original receipts, costs, outstanding charges and evidence locations. Stop dependent cases on [condition]. No paid retry, redesign, delegation or choice of winner.

Track owner, input, status, resource, original attempt, evidence and cost. Distinguish queued from admitted jobs. Account for slow, missing, skipped and inconclusive cases. Confirm a shared fault before holding repeats. Only the coordinator interprets results and designs follow-ups.

## Cognition Lab episodes

Use the [campaign runner](../../../scripts/cognition-lab/README.md) for routine episodes. Set the checkpoint, permitted evidence, character, timing, stimuli, model settings, supported seeds, expected effects and limits. Verify the prepared input before paying for answers.

A restore replaces the Lab timeline. Use one driver per Lab and run cases there in sequence. With isolated Labs, a helper can handle another family of matched cases. Otherwise a reader may examine completed records without changing state.

Trace each original job from preparation through dispatch, reply and actual effect. Record request identity, decision or stop reason, elapsed simulation and receipts. Check [both inventories](../../../docs/cognition-lab-guide.md#did-a-promised-physical-action-happen) before crediting a promised transfer. Forced results cannot qualify unassisted behavior.

## Model comparisons and qualitative grading

Set the grading rule before seeing winners. One analyst checks the sample, reference answers, ambiguity and shortcuts. Another audits coverage, timeouts, latency, paid attempts and arithmetic against original records. Verify cases capable of changing the decision yourself.

Score unambiguous answers directly against the answer key. For judgment calls, give eligible readers whole scenarios with related variants, the same rubric and hidden model names and prior marks where possible. Overlap only enough to detect inconsistent grading. Resolve disagreements and revisit affected scores.

Report unanswered cases alongside accuracy on answers. A [sample of previous misses](../../../docs/benchmarks/decision-fallback-models.md) measures recovery there. It cannot establish general quality or when the runtime should escalate.

## Profiles and end-to-end latency

Capture one incident under [approved conditions](../verification.md#choose-the-execution-location). Match request, observer, window, build, scene and completed work. One reader follows input through client waits to the first visible frame. Another follows server admission, simulation, persistence and publication. For server-only work, split CPU stacks from storage calls and waits.

Request call counts, inclusive and exclusive work where available, consequential waits, counterevidence and a minimal follow-up. Align clocks, transport, queues and cache state. Avoid adding overlapping waits. A hot call may be off the critical path.

Handle a known hotspot solo. Add GPU or memory analysis only for a separate supported question. Separate instrumented diagnosis from clean timing. Support [improvement claims](../../../docs/performance/measurement.md#reporting-results) with comparable completed work, units, sample counts and distributions.

## Performance changes and matched comparisons

For two independent costs, keep one candidate here and give one implementer the other. Start from the same corrected control. For example, player-view and save preparation can separate if they leave each other's inputs unchanged. Ask which cost should fall, how to confirm the path ran, what must stay true and how to compare.

Isolate sources and builds or compare sequentially. Routine measurement needs no extra agent. Follow [worker scheduling](../verification-workers.md#parallel-comparisons-and-reuse) for matched repetitions, controls and order. Keep unrelated load off measured workers.

Compare equivalent completed work and failures. Skipping conversation invalidates a complete-play comparison. Verify the integrated result where required. Never add isolated speedups or infer release readiness from [experiments](../../../docs/benchmarks/native-runtime-foundations/README.md).

## Capacity, stress and long-running checks

Choose the population, activity, duration, hardware, decision and stopping conditions before launch. One owner controls load, deadlines and collection through the existing generator and worker scheduler. Extra machines or a long wait create no need for extra agents.

For substantial records, assign a reader off the measured machine to check whether participants moved, made choices, observed changes and completed work. Add backlog or memory analysis only for independent evidence. Separate warmup, steady work, recovery and cleanup. Report attained load, stale views, growth, stalls and why the run ended. Finding a limit does not establish a target pass or authorize a larger campaign.

## Cloud jobs, failed collection and spending

If a job may have run despite a lost result, hold dependent dispatch. One reader traces permitted job history, machine state and export receipts. Another checks reservations, provider usage and settlement. Handle a known command failure solo.

Match the original attempt ID. An export can fail after a paid success. Distinguish incurred, unknown and reserved amounts and check for duplicate totals. Collect existing results before considering new work.

The coordinator alone manages leases, credentials, provisioning and release under [worker recovery](../verification-workers.md#run-lifecycle) and [AWS guidance](../aws.md) where applicable. Verify outputs, cleanup and outstanding commitments. Follow [cost reporting](../verification.md#cost-reporting), including provider-specific rules.
