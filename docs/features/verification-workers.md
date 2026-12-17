# Reusable verification workers — feature specification

Two-worker foundation qualified at `2026-10-31T20:42:27Z`.

The [Rust project specification](../projects/verification-workers-feature-spec.md) covers the stand-alone game, build reuse and retained tool checks. The campaign and paid-execution contracts apply across those workloads.

## Purpose and scope

Run expensive game checks without occupying Mike's computer, while making setup cheap, measurements comparable and ownership unambiguous. Reuse stopped AWS machines with installed tools and dependency caches. Give each experiment a clean source snapshot, database and process lifecycle. Use the existing game profilers and browser tools rather than another test framework.

The [Rust profiler](../maintainers/performance-profiling.md#stand-alone-rust-campaigns) launches the stand-alone game server with a disposable PostgreSQL database. The managed runner records setup, upload and dependency phases, with reports and logs kept outside Git. Earlier AWS runs used checksummed source archives and SSH wrappers. Their evidence retains its original scope. [Earlier remote evidence](../verification/performance/2026-10/attention-runtime.md) · [Worker qualification](../maintainers/completed/2026/verification-workers.md)

## Selected behavior

- Short, inexpensive static/correctness checks normally stay local. Sustained server profiling, expensive storage/population experiments and resource-heavy checks use a dedicated worker when available. [Verification policy](../../.agents/rules/verification.md#choose-the-execution-location) owns the selection, including user overrides and the continued ban on GitHub Actions.
- The default pool capacity is two; explicitly configured pools support 1–128 slots. Every campaign specifies its own `concurrency`, independently of job count. Secure that complete initial capacity before any experiment starts; never silently reduce the request. The scheduler assigns distinct jobs automatically and reuses freed hosts for queued jobs. Each job claims the whole worker exclusively, even for functional checks. Sharing CPU, database or disk would complicate cleanup and invalidate performance comparisons; no simultaneous shared-job mode is part of this design.
- A claim identifies a task, worktree, immutable source, experiment and deadline. It covers preparation through cleanup, including a planned sequential comparison, but not unrelated coding time. Attached campaigns stop on submitter-lease loss; explicitly durable campaigns continue under their original cloud deadline and funding. Neither a stale tag nor an expired timestamp grants ownership.
- Two warm-cache slots are retained by default; temporary burst slots terminate after clean export. Stopping a warm worker retains tools and caches on encrypted EBS; it preserves no live game and needs no hibernation. Fresh installation means installing OS/toolchain/database prerequisites; reuse skips it. Pnpm reuses unchanged package content across lockfile changes while each workspace gets a validated fresh installation. The current worker uses the pinned Linux environment in the technical contract.
- Transfer a compressed, checksummed source snapshot. No push is required just to test. A cached Git fetch of an exact commit is an optional later transport only if timing demonstrates a benefit; moving-branch pulls and long-lived repository credentials are excluded.
- Each case has ordered trusted-tool steps, optional read-only input bundles and fresh declared database aliases. Seed-only work exports its requested artifact before cleanup; dependent work uses that exact output in a later campaign. One report includes every planned job and explains setup, actual work, logs and cleanup, preserving failures. Release returns after verified cleanup; it does not hold the agent for the idle-stop delay. Collection is bounded and resumable; required results cannot expire before verified collection. Workload questions select duration; cold/warm overhead is measured, not promised.
- Server speed, frame pacing and input-to-visible response are separate outcomes. Use packaged Unreal and a representative graphics device for rendered gameplay. Browser-tool checks measure their own behavior. [Machine and device policy](../../.agents/rules/verification-workers.md#standard-speed-test-worker)

## Agent journeys and failure behavior

**Ordinary feature check:** an agent chooses focused checks through Verification, runs cheap ones locally and reports their scope. It does not load cloud implementation details or start a worker merely because tests exist.

**Before/after performance comparison:** an agent pins both sources and matching workload/settings, reserves a cloud share of the task budget and claims one worker. Each ordered case gets fresh source/database preparation and measured activity; old-case commands cannot affect the next case. Save both results and release after cleanup. Cold/warm state and hardware remain recorded comparison conditions, not assumed equivalent after stop/start.

**Concurrent worktrees:** admission reserves a complete slot set and one conservative cloud amount atomically. Other campaigns receive an explicit capacity/funding refusal and can do independent work; admission between campaigns is best effort. Within an admitted campaign, jobs wait durably and take freed hosts automatically, with bounded scheduling and point-key worker callbacks. A worktree/job never creates another spending allowance. Claims cover execution, not unrelated coding time.

**Lost owner or uncertain execution:** missed heartbeats stop further dispatch. The supervisor terminates owned work; recovery confirms old processes and commands cannot resume before reuse. A failed database cleanup or uncertain late command quarantines the machine. A cancelled command is never silently replayed. Another worker may serve independent work within the same cap; replacing a quarantined machine does not create an extra unaccounted slot.

**Interactive graphics check.** Use the packaged Unreal procedure for current gameplay. The earlier browser-game capture used a private tunnel, shared start signaling and a device claim. Its recorded workflow remains available at the pinned source. [Current Unreal procedure](../../apps/unreal/README.md#optional-local-mac-smoke-check) · [Historical worker evidence](../maintainers/completed/2026/verification-workers.md)

## Acceptance and stages

The [foundation tracker](../maintainers/completed/2026/verification-workers.md) and [campaign tracker](../maintainers/verification-workers.md) own execution order, demonstrated scope and remaining fleet qualification. Native framework implementation does not establish actual 100-host concurrency. Explicit typed paid execution uses the shared service; full cognition-Lab matrix integration remains future VW09 work. Required passes establish exclusive ownership, stale-owner rejection, clean reuse, source fidelity, aggregate spending admission, crash cleanup and reliable result retrieval. A cold and warm standard experiment must produce a complete stage timeline and actual gameplay/progress evidence. Measure overhead and cache benefits; no guessed speedup is a pass threshold. Report poor results and their bottlenecks before designing extra infrastructure.

Current rendered gameplay acceptance and capacity gates remain with their feature owners. New automated test authoring still requires Mike's request. Use existing tooling and controlled disposable fault scenarios. [Unreal device and gameplay checks](../maintainers/unreal-engine-5-migration.md)

## Maintained records

- Implementation and qualification: [VW01–VW04](../maintainers/completed/2026/verification-workers.md).
- Parallel native framework and future paid/Lab integration: [Campaign scope](../projects/verification-campaigns-feature-spec.md), [VW05–VW10](../maintainers/verification-workers.md). Applied quotas and measured evidence constrain available execution capacity.
- Operational defaults, limits and lifecycle: [Technical design](../technical/verification-workers.md). These are development infrastructure limits, not gameplay rules; no separate gameplay limits inventory applies.
- Agent procedure: [Managed verification workers](../../.agents/rules/verification-workers.md).
- Open product decisions: None. Deployment must resolve current prices, available instance/image IDs and access from the selected project; those are implementation facts, not authority to spend or provision from this document alone.
