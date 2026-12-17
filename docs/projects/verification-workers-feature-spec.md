# Reusable verification workers — feature specification

| Status      | Current progress                                                                                                     | Last updated |
| ----------- | -------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | The managed batch runner supports Rust profiling and retained browser tools. Rendered gameplay uses packaged Unreal. | 2026-12-10   |

The [managed campaign feature](../features/verification-workers.md) owns shared campaign behavior and prior worker qualification. This project tracks the Rust server’s build, hosted preparation and rendered checks.

## Purpose and scope

Run expensive game checks without occupying Mike's computer, while making setup cheap, measurements comparable and ownership unambiguous. Reuse stopped AWS machines with installed tools and dependency caches. Give each experiment a clean source snapshot, database and process lifecycle. Use the existing game profilers and browser tools rather than another test framework.

The [current Rust profiler](../maintainers/performance-profiling.md#stand-alone-rust-campaigns) launches the stand-alone server with its own disposable PostgreSQL database. The held-worker Rust compilation comparison has measured evidence. Fresh-machine versus stopped-worker preparation and representative graphics remain unqualified. Reports and logs stay outside Git. [Earlier remote evidence](../verification/performance/2026-10/attention-runtime.md) · [Rust build-reuse evidence](../maintainers/verification-workers.md#verified-rust-build-reuse--november-25-2026)

## Selected behavior

- [Verification policy](../../.agents/rules/verification.md#choose-the-execution-location) selects the location for correctness checks, speed tests and disruptive local workloads. It owns the approved client-device exception, unavailable-environment handling and the ban on GitHub Actions.
- Default to two reusable worker slots for independent ready experiments. An explicitly configured larger pool needs verified capacity and an admitted campaign budget. Parallel dispatch is the default when those conditions hold. Each experiment keeps its ordered repetitions on one exclusive worker. Ten agents can share this small pool over time; concurrent experiments have separate processes and PostgreSQL. [Worker scheduling](../../.agents/rules/verification-workers.md#parallel-comparisons-and-reuse) owns admission and coordination.
- A claim identifies a task, worktree, immutable source, experiment and deadline. It covers preparation through cleanup, including a planned sequential comparison, but not unrelated coding time. Losing the owner stops the run safely. Neither a stale tag nor an expired timestamp grants ownership.
- Stopping retains tools and caches on encrypted EBS; it preserves no live game and needs no hibernation. Fresh installation means installing OS/toolchain/database prerequisites; reuse skips it. Pnpm reuses unchanged package content across lockfile changes while each workspace gets a validated fresh installation. Build once for matching inputs and reuse verified artifacts across repetitions under the [build identity contract](verification-workers-tech-design.md#verified-build-reuse). Cache misses or changed inputs prepare the required build before measurement.
- Transfer a compressed, checksummed source snapshot. No push is required just to test. A cached Git fetch of an exact commit is an optional later transport only if timing demonstrates a benefit; moving-branch pulls and long-lived repository credentials are excluded.
- One report explains setup, actual gameplay, logs and cleanup, preserving failures. Release returns after verified cleanup; it does not hold the agent for the idle-stop delay. Required results cannot expire before verified collection. Workload questions select duration; cold/warm overhead is measured, not promised.
- Server speed, frame pacing and input-to-visible response are separate outcomes. A full-game smoothness claim requires packaged Unreal on a representative graphics device. Record the device, display and network conditions. A browser-tool job on a CPU worker can establish functional behavior in that tool. [Machine and device policy](../../.agents/rules/verification-workers.md#standard-speed-test-worker)

## Agent journeys and failure behavior

**Ordinary feature check:** an agent chooses focused checks through Verification, runs cheap non-timing ones locally and reports their scope. It does not load cloud implementation details or start a worker merely because tests exist.

**Before/after performance comparison:** an agent pins both sources and matching workload/settings, reserves a cloud share of the task budget and claims one worker. Each ordered case gets fresh source/database preparation and measured activity; old-case commands cannot affect the next case. Save both results and release after cleanup. Cold/warm state and hardware remain recorded comparison conditions, not assumed equivalent after stop/start.

**Concurrent worktrees:** one claimant wins a worker atomically. Others receive busy status with current claim/deadline and wait boundedly or do independent work. Another worker may serve an independent claim within the pool cap. A campaign freezes its job order and may reserve only the capacity it can fund. Allocation between campaigns is best-effort.

**Lost owner or uncertain execution:** missed heartbeats stop further dispatch. The supervisor terminates owned work; recovery confirms old processes and commands cannot resume before reuse. A failed database cleanup or uncertain late command quarantines the machine. A cancelled command is never silently replayed. Another worker may serve independent work within the same cap; replacing a quarantined machine does not create an extra unaccounted slot.

**Interactive graphics check.** Use packaged Unreal to exercise real game controls and record the network, client and server conditions. Keep rendered movement separate from clean server measurements. The former attached browser-game capture remains historical evidence. [Packaged Unreal procedure](../../apps/unreal/README.md#optional-local-mac-smoke-check) · [Historical capture](../technical/verification-workers.md#remote-browser-integration)

## Acceptance and stages

The [VW tracker](../maintainers/verification-workers.md) owns execution order and exit criteria. Required passes establish exclusive ownership, stale-owner rejection, clean reuse, source fidelity, aggregate spending admission, crash cleanup and reliable result retrieval. A cold and warm standard experiment must produce a complete stage timeline and actual gameplay/progress evidence. Measure overhead and cache benefits; no guessed speedup is a pass threshold. Report poor results and their bottlenecks before designing extra infrastructure.

Current input-to-rendered response and frame-pacing evidence belong to the existing Unreal and gameplay trackers. New automated test authoring still requires Mike's request. Use existing tooling and controlled disposable fault scenarios. [Unreal device and gameplay checks](../maintainers/unreal-engine-5-migration.md)

## Maintained records

- Implementation and qualification: [VW01–VW04](../maintainers/verification-workers.md).
- Operational defaults, limits and lifecycle: [Technical design](verification-workers-tech-design.md). These are development infrastructure limits, not gameplay rules; no separate gameplay limits inventory applies.
- Agent procedure: [Managed verification workers](../../.agents/rules/verification-workers.md).
- Open product decisions: None. Deployment must resolve current prices, available instance/image IDs and access from the selected project; those are implementation facts, not authority to spend or provision from this document alone.
