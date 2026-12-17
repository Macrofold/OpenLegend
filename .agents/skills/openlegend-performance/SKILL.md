---
name: openlegend-performance
description: >-
  Read before planning, implementing or reviewing executable behavior or runtime data flow,
  including ordinary features and new files. Also use for scaling/latency investigations;
  exclude prose, comments and non-executable formatting.
---

# Bound work and preserve meaning

Before choosing an algorithm and when reviewing it, trace one complete operation through its callers and nested helpers. Identify who fetches, scans, serializes, copies or transfers data, which results callers use, and where those costs repeat across requests, objects, observers or frames. Separate setup from recurring cost and identify what grows with the input. A bounded result does not prove bounded work.

## Hidden work and reuse

When defining or changing a shared helper whose signature hides substantial work, describe that work in its doc comment (for example, a database query, a history scan or encoding a buffer for another process). Tell callers when they can reuse the result and who releases any retained resources. When calling it, check whether an earlier stage already prepared what you need.

Use existing semantic owners and query helpers. When several stages need the same preparation, do it at the first actual use and pass the result while its inputs, permissions and lifetime still match. A freshness check may require a new read even within the same operation.

Select eligible candidates and only the fields or proof the caller consumes before expensive preparation. Use exact lookups for known identities and share target-independent work within a compatible read. Use existing indexes first. Add caches, indexes, workers, hierarchy, or batching for a demonstrated cost or clear task requirement, not speculative scale. Reuse must preserve permissions, actual dependencies, current-format restoration, ordering, and bounded retention; derived preparation is never another authority.

## Workload and evidence

For input and live world updates, identify work present solely to recover from a lost reply or crash. Keep it outside fresh dispatch, shared simulation turns and unrelated controls. Retain atomic world effects and protections for actual spending, privacy and access. [Gameplay request contract](../../../docs/projects/unreal-gameplay-requests-tech-design.md#what-the-acknowledgements-mean)

Match the evidence to the change. A clear, low-risk removal of repeated pure work can use source reasoning and focused correctness checks. An uncertain or invasive runtime optimization is an experiment: attribute cost before editing, then check real-caller correctness and measure isolated before/after effects before adoption. Prioritize demonstrated recurring gameplay costs over uncommon workflows, while preserving required scope and serious correctness protections regardless of frequency. Record gameplay-rule changes as world-design decisions within authorized scope and explain the changed behavior. Claims of faster complete behavior need representative complete-path measurements; fewer helper calls alone are not sufficient.

Use [Verification](../../rules/verification.md#choose-the-execution-location) for execution location. Server speed comparisons use the standard AWS worker by default. Player-visible timing can use a client device covered by Developer’s standing approval for that purpose. Distinguish ordinary workload, required capacity, required measurements, and exploration. Stress only the relevant dimensions. Specify the question and stopping condition before expensive experiments. Repeat for a defined purpose, including variance and reproducibility; do not search for a favorable run. Preserve actual simulation progress, mechanical and privacy semantics, and honest failed results.

Load only the matching detailed contract below. An ordinary feature reads this core, not every performance chapter or historical report. Relevant high-risk behavior still requires its full contract.

- For repeated collection work, staged preparation or optional enrichment, caches, retained data or changed prepared reads, read [Preparation, reuse and retained data](../../../docs/performance/preparation.md).
- For queues, workers, asynchronous coordination, recurring scheduling or changes to storage, recovery or optional data waits on gameplay input or publication, read [work placement](../../../docs/performance/scheduling.md#work-placement-and-buffering) and the applicable scheduling sections. This includes a caller that introduces a wait through an existing helper.
- When adding, changing or diagnosing a runtime limit, read [Limit rationale and revision](../../../docs/limits/README.md#entry-structure) and the affected inventory, including provisional defaults.
- For database access and its callers, schema/indexes, saved-record codecs/diffs, snapshots or persistence preparation, read [Storage execution and transactional persistence](../../../docs/performance/storage.md).
- For movement, geometry, navigation preparation or sensory candidate work, read [Spatial, navigation and sensory performance](../../../docs/performance/spatial.md).
- For collecting/interpreting performance, optional instrumentation or benchmark drivers, read [Performance measurement and interpretation](../../../docs/performance/measurement.md).

No benchmark, questionnaire or new instrumentation is required merely by loading this guidance. No optimization is needed when the existing design meets the task's requirements and review finds no actionable performance issue.
