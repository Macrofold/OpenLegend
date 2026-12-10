# NPC decision-study inputs

These world-owned JSON files implement selected [authored packets](../../../../../../docs/worlds/base/npc-decision-study/README.md) for the maintained [Cognition Lab adapter](../../../../../../scripts/cognition-lab/README.md). They are experimental inputs, not installed gameplay actions, initial-world state or measured NPC behavior.

## First comparison

[S160-baseline.json](S160-baseline.json) lists six distinct episode positions: coarse and sophisticated inputs, three repeats each. The two context files contain only permitted model input. Their sole difference is two sophisticated memories about yesterday’s picking and the usual travel time. Identity, bodily condition, obligations, stock, references and offered actions are identical.

[S160-review.json](S160-review.json) records the question, sources, production limits and defensible choices. [review-policy.json](review-policy.json) owns the quantitative review rubric. Episode `reviewer.files` names these exact local files for the adapter to retain separately from the context. No expected response, case title, production status or reviewer truth belongs in a model request.

Campaign declarations may name an ordinary episode file or an authored repeat group `{ "template": "S160-coarse-r01.json", "runs": [{ "id": "S160-scene-coarse-r01", "repeat": 1 }] }`. Each group reuses that complete wrapper and changes only the explicitly listed run ID and repeat number. The planner expands it into independent frozen episodes before execution; `expectedPositions` counts expanded runs. Context, settings and reviewer material cannot be overridden by a repeat entry.

Before planning a real comparison, materialize a private declaration with the **actual built host’s source revision** and exact selected configuration. The checked-in declarations identify the checkout used as the authoring base. Freeze the actual host revision together with exact case, packet and action revisions before dispatch. Retain input digests and the case’s original source revision separately. Empty episode configuration selects the configured server binding; verify and freeze the same effective model/settings for all compared positions before dispatch. A configured default may change and is not itself an exact model identity.

Start with prepare-only inspection through the maintained adapter. A prepared input is not a sent input, and controlled transport output is not a genuine NPC response. Provider execution, its aggregate calls/deadline/concurrency and funding remain under the current task’s authorization and the shared admission owner. No fixture creates an additional allowance or permits a retry.

## Startup panel and reserved cases

[startup-panel.json](startup-panel.json) declares S200’s ordinary greeting and paired two-turn decisions for S189’s meal offer, S96’s witnessed crossing and S192’s later sale report. Each has coarse/sophisticated inputs and three independent repeats: 24 positions, at most 42 calls with the declared fixed generation route. Select only the next useful positions after inspecting S160; this is not an automatic batch or a new suite. The initial [S192 offer contexts](S192-offer-coarse.json) remain a separate opening, outside that panel.

[held-out-confirmation.json](held-out-confirmation.json) reserves S88’s quiet evening and S270’s overnight loan for five fresh repeats per input level after fixing a candidate configuration. All variants of one case stay in the same split. Once any of its outputs informs tuning, replace that held-out case. [startup-review.json](startup-review.json) records the questions, controls, producer assumptions and limits; it is never model input.

Later turns request `precedingEvidence: "own-response"` and name the exact preceding turn. Their contexts supply new circumstances and historical commitments without guessing or reinstating the NPC’s earlier choice. No requested action is enacted. Ada recognizes the companion offering the meal as a different person from the friend whose home is the meeting place. The meal remains an offer. S96 supplies a witnessed traversal without declaring arrival at work or dry clothing. S192 starts from an explicitly seeded earlier entrustment and arrival, then withholds the sale until its report; it does not turn a possibly refused initial wool offer into a completed transfer. These wrappers require the shared continuation controller, not a local dialogue simulator.

[optional-C3-controls.json](optional-C3-controls.json) adds one C/S pair for the locked bridge gate and one two-turn pair for Ada’s separately seeded failed hunt followed by the neighbor’s report that her friend left. These four optional positions allow at most six fixed-generation calls; one observation per arm is not reliability evidence. [Their review declaration](optional-C3-review.json) labels the seeded history, known blocked crossing and testimony limits.

The call ceilings assume fixed generation without fallback. A router, selection route, changed settings or other comparison needs a newly frozen declaration with its actual stage/call allowance and fresh run IDs. The source binding and private evidence rules above apply to every declaration here.

## Other current openings

The [water keeper](../../../../../../docs/worlds/base/npc-decision-study/power.md#s183-water-for-the-lower-gardens), [defeated fighter](../../../../../../docs/worlds/base/npc-decision-study/conflict.md#s300-while-the-other-fighter-can-still-choose) and [gardener](../../../../../../docs/worlds/base/npc-decision-study/community.md#s301-a-stray-goat-in-the-kitchen-garden) entries link to their literal inputs here. They can be frozen for a future experiment. A different packet or frozen reviewer document needs a fresh run ID. Reuse a valid old observation when assessing an unchanged decision. The private exports keep the exact text used in earlier runs.

## Reading and recording results

Grade the exact sent request and retained original response. The shared rubric records categorical hard failures and separate ordinal dimensions with assessable denominators; it does not assign a weighted personality score or prescribe a response. Refusal, quiet, a practical solution and different sensible choices can all pass. Three repeats are an economical first screen, not a reliability guarantee or sufficient evidence for production defaults.

Every real repeat/condition gets its own private `.data/npc-behavior/<case-id>/<run-id>.json`, relative to the repository root. Preserve failed, interrupted, partial and unstarted positions, exact effective settings, actual inputs/outputs, supplied interventions and retained artifact references. Raw outputs and private run files stay outside Git. [The campaign](../../../../../../docs/technical/npc-behavior/experiments.md) owns progression and adoption; [CL14](../../../../../../docs/maintainers/cognition-lab.md#cl14--casebook-controls-and-private-run-evidence) owns tooling evidence.
