# Collecting sustained perception measurements

Run the [sustained workload](witness-sustained.ts) with a fresh database and a private output directory for each run of the integrated Rust release. On a managed worker the case home holds the driver, linked language files and temporary world. Only the report and logs go in the output directory. Retain the full source commit, executable hash, fixture inputs, actor counts, host CPU and memory, PostgreSQL version and placement, configured rate, instrumentation, and competing host load. Record cold launch through the first usable authorized player view separately. Wait for the first authorized update showing at least one elapsed game second after Resume, then run the declared warmup before starting the five-minute measurement and record any drain or cold reopen separately. Preserve refusals, closed streams, pauses and technical holds in the run evidence. Repeat matched runs and retain their spread. [Qualification order and workload](../../docs/projects/attention-and-scenes-runtime-design.md#102-measurements-and-pass-conditions) · [Performance reporting](../../docs/performance/measurement.md#reporting-results)

The existing Rust profiling campaign is pinned to a different opening. Its fixed contract covers 180 seconds, one player, ten human NPCs, fifteen animals, 1,162 scenery records, 34 walks, two steering gestures and two controlled conversations. Use the [profiling campaign](profile-campaign.ts) for those inputs. The previous TypeScript runner that used the standard and substantial scenarios was retired when the stand-alone Rust server became the runtime. [Pinned Rust workload contract](rust-profile/contract.ts) · [Earlier sustained scenario evidence](../../docs/verification/performance/2026-10/attention-runtime.md#final-source-workload-and-outcome)

## Movement with fixed visibility

Use this short benchmark to repeat the [1 and 25 player comparison](../../docs/verification/ground-movement-conflicts.md#movement-with-fixed-visibility) on a committed build containing the benchmark. Follow the [managed worker procedure](../../.agents/rules/verification-workers.md#run-lifecycle) with an allocated task and the [pinned tools, driver and language bundles](../../docs/maintainers/performance-profiling.md#stand-alone-rust-campaigns). Planning checks those inputs locally. Review the estimate before running.

```sh
PLAN="$(mktemp -d)/visibility.json"
pnpm benchmark:visibility plan "$TASK_ID" "$PLAN" HEAD
pnpm verify:worker plan "$PLAN"
pnpm verify:worker run "$PLAN"
```

Replace `HEAD` with another commit to compare builds. One standard worker reuses a single release across [30 interleaved runs](witness-visibility.ts). Each starts fresh Main with ordinary saving, no speech or model calls, five seconds of warmup and 12 measured seconds. One headless process controls separate signed sessions and streams. Each player alternates destinations every second, starting at 150 ms plus 29 ms per additional player.

Each population runs three times with normal perception, recurring perception and bystander updates off, and those updates replaced by fixed lists of 0, 4 or 24 basic poses. Fixed 0 still looks up the viewer. Groups of five see each other at 4. Solo uses existing NPCs and animals. Only the worker build enables the `benchmark-visibility` feature. These controls measure the combined cost of perception, detailed views and resulting saves. They cannot isolate any one of those costs or predict rendered latency.

In the collected `visibility/cases/main/results/`, read `summary.json` alongside `series.json`, `toolchain.json` and each run’s `result.json`. The first player’s stream supplies `streamSpeedPercent`. Updates can arrive late at either end of the window. Check `serverSpeedBoundsPercent` for the range supported by the stream and the server’s Inspect readings. A missing reading leaves that side of the range unknown across repeats.

Check `fullWorkload`, game seconds, late replies and missing motion before comparing CPU, HTTP, movement and stream bytes. A skipped or refused click, missing saved player movement or stationary assigned player pair makes the workload incomplete. Peer timings use changed positions, with exact matches and matches including farther positions reported separately. Compare the same routes, opening, schedule, hardware and completed work across builds. Keep failed runs with their logs.

## Reproduce the inputs

Run from the integrated checkout with its pinned Node dependencies installed. Use the Rust game server and checked language directory from the same release preparation. The archived provider helper needs Node.js 22.23.2 or compatible and an OpenSSL 3-compatible command on PATH. The release build command is `(cd native && cargo build --locked --offline --release -p openlegend-game-server)`. See the repository's [release instructions](../../README.md#run-the-stand-alone-rust-server) for language preparation. Use a dedicated loopback PostgreSQL cluster on the speed-test worker. The runner creates a fresh database for each invocation and drops it after the server stops. Supply no provider credentials or existing game database.

The signed workload client reuses the stream decoder from `native-runtime-foundations/nsc04-joined-ordinary-20261123/driver.tar.gz` in the Open Legend verification directory. Mount that archive as a read-only case input on the worker. Its SHA-256 is `0e1655cff19c8bfa546279cb581df89fd4c0454cc8501eeba05496db4e238260`. The sustained entry point verifies the bytes of the archived stream reader and only the provider or process-accounting helpers the case uses. The workload uses the existing release exporter, native listener and per-player server-sent event connections. Its movement client and operator requests share the HTTP code for signed requests and use separate request limits. The movement client owns the schedule and records one movement observation per command plus a single clock series.

```sh
export OPENLEGEND_BUILD_DATABASE_ADMIN_URL='postgresql://WORKER_USER@127.0.0.1:5432/postgres'
RUST_SERVER="$PWD/native/target/release/openlegend-game-server"
LANGUAGE_DIR=/absolute/path/to/checked/language
DRIVER_ARCHIVE=/absolute/path/to/driver.tar.gz
RUN_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/witness-sustained.XXXXXXXX")

sha256sum "$DRIVER_ARCHIVE"
for specimen in normal:1 normal:25 crowd:1 crowd:25; do
  scenario="${specimen%:*}"
  players="${specimen#*:}"
  node --import tsx scripts/performance/witness-sustained.ts \
    "$scenario" "$players" 300 "$RUN_ROOT/$scenario-$players" \
    "$RUST_SERVER" "$LANGUAGE_DIR" "$DRIVER_ARCHIVE"
done
RUN="$RUN_ROOT/crowd-25"
```

Use 8 in place of 300 for the connected rehearsal, in fresh output directories. The 300-second runs have a ten-second warmup with ten scheduled moves per player. The eight-second rehearsal has a five-second warmup with five scheduled moves per player. At the start of a run each player independently takes control and receives a real authorized stream reset. During play each actor attempts one alternating-destination movement request per second. The first offer is 150 ms into its second, with 29 ms of staggering per additional player. Presence renews every five seconds per player. The normal opening adds three ordinary Speak requests 250 ms apart starting four seconds into the measured window, then one at each of 60, 120, 180 and 240 seconds. Each speech offer starts with a signed map preview (`at`). The caller records command dispatch separately (`sentAt`) and stops that offer if the words would share map areas. The normal opening uses a simulated $2 session allowance shared by held background calls and Speak, with only the archived loopback provider. Check `coverage.allSpeechAcceptedAndSaved` and `provider.heldRequests` independently. The server can still schedule NPC decisions and send requests to that local endpoint. The endpoint holds each request without supplying a model result. The counter is cumulative across disconnects. Require zero completed provider exchanges and check saved job statuses. This preserves plain speech and isolates runs from provider outcomes and external spending. The crowd arms configure no AI allowance or provider.

| Case                        | Players | NPCs | Animals | Root objects | Scheduled moves in 300 s | Scheduled moves in 8 s |
| --------------------------- | ------: | ---: | ------: | -----------: | -----------------------: | ---------------------: |
| Exact Main opening          |       1 |    6 |      19 |           75 |                      300 |                      8 |
| Main with 24 added visitors |      25 |    6 |      19 |           75 |                    7,500 |                    200 |
| Crowded meadow              |       1 |   99 |     100 |          200 |                      300 |                      8 |
| Crowded meadow              |      25 |   75 |     100 |          200 |                    7,500 |                    200 |

The single-player Main case uses the usual combined authored opening and default seed 73. The 25-player Main case preserves that content and adds 24 controlled people on separate outdoor lanes. The crowded meadow uses seed 73 in both arms and keeps the same human, wildlife and root object placements while changing which people are controlled. It uses 50 deer, 50 hares, 196 placed resource patches, four pastures and solid rock gaps. Root object counts are independently placed non-living entities. Authored terrain and decorative scenery records are separate. The six authored Main NPCs start without queued physical work. Expect native animal movement, visible stream changes and live saves in every run, and saved NPC actions or placement changes in the crowd rehearsal.

Each crowd NPC starts with an ordinary eight-leg plan. The one-player crowd starts with 792 planned legs; the 25-player crowd starts with 600. A clear 80-metre route takes about 12 real seconds at the authored clock and walking speed. The Rust action executor accepts this finite ordinary plan and rejects a repeating requested walk. The current runner has no supported way to keep these NPCs independently active for five minutes with providers disabled. Use the crowd cases to measure the actual finite-plan specimen and publish that activity horizon with any result. The crowd qualification remains open. [Walking plan bound](../../packages/domain/src/worlds/base/plan-rules.ts) · [Rust activity validation](../../native/simulation/src/plans/activity/frontier.rs)

The existing fixed scheduler holds at most one movement request in flight per player. The client discards each applied view after checking current movement and retains compact command, stream, and clock evidence. It reports slots crossed while waiting as `late-skipped`, preserves request refusals, and never sends a late catch-up burst. It checks the deadline at dispatch and lets already sent requests finish during a bounded drain. Compare actual dispatches, acknowledgments and scheduled slots for each player. A warmup request dispatched during measurement is reported separately and cannot fill a measured slot. The five-minute runner exits unsuccessfully if any scheduled move is skipped or refused. A successful short rehearsal covers basic connected activity. The full operating gate also requires speed, delivery, Unreal presentation and late NPC activity evidence.

If the dense meadow cannot finish cold activation, the optional `districts` argument selects four neighborhoods with the same total roster, native work and object counts. Each neighborhood has 25 people and 25 animals. The initial horizontal candidate count within 28 metres averages about 23 other people and 24 animals per human in the four neighborhoods, compared with about 70 and 67 in the dense opening. These counts are before sight and occlusion checks. Report the less-overlapping case under its own workload name.

```sh
node --import tsx scripts/performance/witness-sustained.ts crowd 25 8 "$RUN_ROOT/crowd-25-districts" \
  "$RUST_SERVER" "$LANGUAGE_DIR" "$DRIVER_ARCHIVE" districts
```

## Initial fitted-combat comparison

Use a standard managed worker. In one fresh Main opening per arm, the first signed player begins aiming at Ada one and four seconds into the eight-second measurement and releases each deliberate point shot when the visible control is ready. The other connected players receive updates from their own stationary bodies and initiate no actions. The same executable, opening, art, input schedule and total signed players apply to both arms. The fitted arm installs Ada's exported fit and the coarse arm uses the ordinary body collider. Paid inference stays off. The short case checks the first connected combat workload. Broader crowd, material, melee and sustained acceptance still use the [combat qualification plan](../../docs/projects/physical-combat-contact-tech-design.md#cost-delivery-and-acceptance).

Use a new output directory below the managed case results directory, such as `{results}/trial`, and select an exact packaged receipt through the existing asset approval rules. Mount only that receipt and Ada's digest-named JSON under its adjacent `combat-fits/` directory. The script verifies the pinned receipt and fit bytes in both arms. Both inputs belong outside Git. The existing [managed worker procedure](../../.agents/rules/verification-workers.md#run-lifecycle) owns admission, resource limits and collection.

```sh
node --import tsx scripts/performance/witness-sustained.ts combat "$PLAYERS" 8 "$NEW_OUTPUT" \
  "$RUST_SERVER" "$LANGUAGE_DIR" "$DRIVER_ARCHIVE" \
  "$ARM" "$FIT_RECEIPT" "$FIT_RECEIPT_SHA256"
```

Freeze the build and receipt hashes and use `PLAYERS=1` and `PLAYERS=25` in separate comparisons. Use `ARM=coarse` or `ARM=fitted`, three alternating pairs per population and one standard worker per comparison. Verify the first connected pair before spending on the remainder. Each result includes request outcomes, committed receipts, actual hits and damage, fit evidence, game time delivered, CPU sample cuts, memory, and connection-level stream bytes. Compare only runs with equivalent gameplay and completed game time. A difference in harm, reactions or completed work can make a cost comparison inconclusive and belongs in the evidence. Retain failed or unfinished arms. [Measurement rules](../../docs/performance/measurement.md#planning-comparisons)

The combat report separates accepted and saved commands, saved hits, and the signed clock reaching those hit times. Clock progress alone does not show whether the client received an impact. If readiness does not arrive before the shot deadline, use the last signed receipt and any observed action or readiness change to distinguish late updates from a visible loss. The saved incoming direction can help compare rays. A later ready frame can change earned steadiness, so identical inputs and release schedules alone do not establish a matched collision workload.

## Connected rehearsal on the base Rust build

The original November 25 local rehearsal used Rust source `4c0aa405c0c2c744f81f3a38a4ccdd6bc98282b7`, executable SHA-256 `811ab75e872ae7145d655f428db868bdb4adf32f8c509df440b841cede3ece1e`, and disposable PostgreSQL 14.17 databases. The normal cases used 16 measured seconds and the crowd cases used 12. These are activity checks. The integrated performance runs belong on the standard worker.

| Opening                        | Measured moves accepted / scheduled | Streams delivering patches | Players / NPCs / animals with saved placement changes | Outcome                                                                                                                                                                                                                               |
| ------------------------------ | ----------------------------------: | -------------------------: | ----------------------------------------------------: | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Exact Main, 1 player           |                             16 / 16 |                          1 |                                            1 / 0 / 18 | All 16 move receipts and three speech receipts were visible in the database before shutdown.                                                                                                                                          |
| Main with 24 added visitors    |                           400 / 400 |                         25 |                                           25 / 0 / 18 | A changed position reached every stream. The final read found 388 measured move receipts and all three speech receipts.                                                                                                               |
| Dense meadow, 1 player         |                                   — |                          — |                                                     — | The listener started and the signed stream attached. The native writer refused to save perception before the measured phase.                                                                                                          |
| Dense meadow, 25 players       |                           300 / 300 |                         25 |                                          25 / 75 / 79 | The final read found 250 measured move receipts. All 25 streams saw a position change overall. The clock did not advance during the measured window and only four moves could be matched to a changed stream position in that window. |
| Four neighborhoods, 1 player   |                              9 / 12 |                          1 |                                          1 / 99 / 100 | Movement reached the stream and the ordinary saves. Three measured offers were skipped. A repeat exited at the native recording byte allowance.                                                                                       |
| Four neighborhoods, 25 players |                            39 / 300 |                         25 |                                         25 / 75 / 100 | Every player had at least one move accepted and saved. The server exited after the current perception recording cohort exceeded its native byte allowance.                                                                            |

Both Main runs held six local model requests, completed zero model exchanges and incurred zero external spend. Every started database in the table was removed. The database observations show ordinary committed saves. If the server exited, the final observation reads the saved prefix it left behind. The dense one-player failure came from `Perception save requires complete current ownership and allowance.` The four-neighborhood 25-player failure reported `Current recording cohort exceeds native byte allowance.` Keep these failed cases in the evidence. The source and results belong to the rehearsal and do not establish five-minute capacity.

The reviewed collector was checked against the same Rust executable. A one-player Main run accepted 8 of 8 measured moves. The 25-player Main run accepted 269 of 300 measured moves. Every tab in both runs received measured patches and an action-correlated movement update, and the game saved all three speech commands in each run. A follow-up eight-second Main run confirmed that all eight dispatched moves reached the stream and had accepted receipts in ordinary saves. An intentional stop before the second scheduled database snapshot preserved the first snapshot and partial command evidence. Full-window clock estimates and bounds were unavailable on that stop. These local checks confirm the reporting paths. Integrated capacity evidence remains open.

## Integrated 10 GiB host on November 25, 2026

Campaign `67c156d8-ef91-4b02-9e62-aefed440a2f3` used source `e61677c5b1f6aab53104d76b3cb424e0083258cf`, release SHA-256 `50b570441643d365172def1d94c92aa761f383f5d7978d20d0f8b6e6801e5034` and the pinned driver above. Slot 2 was a managed `m7i.xlarge` with four vCPUs and 16 GiB of provisioned RAM. Each run used an independent disposable database. Campaign `b12e4b9a-839b-4d48-ae24-efba45d0650d` built the same game source but tried to write to a read-only case directory. Its five scenarios never started. The retry put the working files in the case's writable home and exported the reports and logs.

The preceding 2 GiB diagnosis used integrated source `3a408a1f22f4869570abd40339900bf0665ee78b` with the retained diagnostic patch. The dense scene refused another 3,457,168 bytes while rebuilding predecessor save headers for 100 owners, with 948,871 bytes available. The district scene refused a 193,430-byte recording lookup with 54,979 bytes available. Both shut down on those refusals. The repaired build reserves the copied buffers and treats a genuine shortage as retryable. Its [10 GiB allowance](../../docs/limits/native-simulation-core.md#nsc-l03--requests-captures-and-pending-data) was measured with those repairs together.

**Main, one player.** Over one 300-second window after ten seconds of warmup, server CPU was **47.38% of one logical core** and exclusive PostgreSQL CPU was **5.64%**. The signed load client used 1.95% and the harness used 0.22%. Game speed was bounded between **99.983% and 100.016%** of the intended rate. The stream advanced 17,999.994 of 18,000 offered game seconds. Ten-second stream observations showed no growing shortfall. They do not expose the clock's private debt. Combined server and database CPU was 8.84 ms per observed game second.

All 300 measured walks were accepted, reached the stream and had saved receipts. All seven speech requests were saved. The held local provider completed no inference. Nineteen animals changed position. The database reached save revision 301 from revision 1. The 300 command response samples were **5.85 / 5.88 / 7.32 ms** (median / average / p95). The 300 first movement receipts were **35.66 / 36.95 / 55.18 ms**. The case measured stream receipt. The separate browser-display and server-emission measures remain open. Peak sampled server RSS plus PostgreSQL group memory was 486.34 MiB. One intermediate resource sample was unavailable, with both measurement boundaries present. The lifetime temporary reservation peak was 106.49 MiB.

**Crowd, eight measured seconds per case.** Each scene had 100 people, 100 animals and 200 root objects. Every game process remained live through the final save read, stopped cleanly and released its reservations. Each database was removed. All NPCs and at least 82 animals moved in saved state. The cases still fell short on clock progress or timely movement delivery.

| Layout and players | Server CPU (% of one core) | PostgreSQL CPU (% of one core) | Stream progress (% intended) | Moves accepted / streamed / saved out of scheduled | Sampled server and DB memory (MiB) | Lifetime transient peak (GiB) |
| ------------------ | -------------------------: | -----------------------------: | ---------------------------: | -------------------------------------------------: | ---------------------------------: | ----------------------------: |
| Dense, 1           |                      98.49 |                           1.48 |                         4.73 |                                     3 / 3 / 2 of 8 |                           1,506.05 |                          6.78 |
| Districts, 1       |                      99.63 |                           2.72 |                         0.00 |                                     2 / 0 / 1 of 8 |                           1,261.93 |                          2.58 |
| Dense, 25          |                     101.05 |                           0.60 |                         0.00 |                                   0 / 0 / 0 of 200 |                           1,643.94 |                          6.60 |
| Districts, 25      |                     100.41 |                           1.68 |                         0.00 |                                 29 / 0 / 14 of 200 |                           1,307.81 |                          2.67 |

The dense one-player case met the short rehearsal's minimum and completed three real movements, with two saved at the final read. The other three failed their movement or patch-delivery assertions. Dense 25 returned busy for all 75 movements it dispatched and for both clock probes, which waited about five seconds. The exact full-window speed bounds were unavailable in that case. Districts 1 had an exact zero progress interval. Districts 25 had an upper bound of 0.522%. The server consumed about one core in all four, while database CPU stayed below 3% of a core and saves advanced by the final read. These observations establish a server throughput bottleneck. They do not identify the individual operation holding the writer. The fixed-length NPC plans also leave sustained independent crowd activity unqualified.

**One dense writer diagnostic.** Campaign `2e747866-d3fc-40ae-bde6-b2981e1ce111` built the same source with the recorder enabled (executable SHA-256 `72bec32bacd57d60046eff9358fd0a1451eb7dcdbc5aa86c52e2ffec40189dfa`). The recorder covered the five-second warmup and eight-second scheduled workload. In the retained warmup trace, one clock turn held world access for 1,201.35 ms of a 1,205.96 ms wait. Within that turn, the union of timed perception segments covered 700.22 ms and changed-save-row encoding covered 111.94 ms. These are wall-clock spans on the same turn. Attention spans can be nested inside perception. The trace hit its bound 2.16 seconds before the measured window, dropping 213,179 trace records and 1,697 other observations. The later five-second refusals have no exact holder assignment. The instrumented replay failed the measured-move save check, then shut down and dropped its database cleanly. Use the clean cases above for throughput.

**Collection and spend.** The three managed campaigns settled at $0.988906 in new estimated AWS usage. The current combined witness ledger estimates $5.431329, with no outstanding reservations. New and cumulative Jev spend were $0. The runner verified clean release and artifact collection, and slot 2 was confirmed stopped. The original failed setup, retry and recorder artifacts remain under their campaign IDs in the local verification archive.

## Game speed and accumulated delay

Use the runner's `start`, `end`, `progress` and `health` observations. The primary signed player's stream supplies the most recently received game clock at the start, at each ten-second boundary and at the cutoff. Keep the receipt timestamp, sample age, configured speed, pauses and navigation preparation. The runner retains the first paused stream receipt in the window even between boundaries. Either a paused receipt or a paused Inspect sample invalidates recovery clock coverage. The runner also uses the signed Inspect account to read `GET /api/performance` at the start, each minute and the scheduled end. Inspect samples the live game clock after request dispatch and also reports pauses and save failures. Keep its dispatch and receipt timestamps and any errors so delayed or failed reads remain visible. On a complete run the client holds control through this last read, even without CPU counters. Warmup and drain frames do not count toward measured patch or position coverage. [Rust performance status](../../native/game-server/src/player_http/operations/performance.rs)

At any checkpoint, intended progress is `60 × elapsed wall seconds` at 1×. The difference between the two received stream times estimates completed game seconds. Dividing completed by intended gives the speed fraction. Subtract completed from intended for accumulated delay in game seconds, or divide that delay by 60 for equivalent real seconds at 1×. The report retains this stream estimate as `streamObservedFraction` and the delay trajectory as `streamObservedShortfallGameSeconds`. Keep the signed values and sample ages. A stale opening update can make stream progress look better than the progress during the measurement itself.

Use `fractionBounds` for the full-window 98% progress check. The runner pairs the stream clock received by the end with the Inspect clock read after the start to find a lower bound. It pairs the Inspect clock read after the end with the stream clock received by the start to find an upper bound. This relies on game time moving only forward in the freshly started fixture. The lower bound must reach 0.98 to establish the progress floor. An upper bound below 0.98 demonstrates a miss. If the available bounds establish neither outcome, report the floor as unverified. An early exit leaves both the full-window stream estimate and the bounds unavailable. Exactly 300 real seconds offers 18,000 game seconds and requires at least 17,640 for the floor. Separately examine the delay trajectory and sample ages for persistent growth. Unexpected pauses and technical holds stay in elapsed time. [Qualification conditions](../../docs/projects/attention-and-scenes-runtime-design.md#102-measurements-and-pass-conditions)

The clean signed caller measures externally observed delay. The Rust timer's private queued debt is unavailable through both the stream and `/api/performance`. If timer attribution is needed, use a separately labeled recorder-enabled run on an equivalent build with `S02.01.offered`, `S02.10` and `S02.01.discarded`, sampling every observation. The difference between their game-microsecond totals estimates debt change across the recorder window when observations are complete. Absolute debt requires a known starting value and aligned samples, and discarded debt can differ from the external delay. Retain recorder losses and boundary uncertainty. [Clock accounting](../../native/game-server/src/game_clock.rs) · [Recorder instructions](../../docs/maintainers/performance-profiling.md#stand-alone-rust-campaigns)

## Movement, streams, and ordinary saves

- Read the `players` evidence. `measured` on a command means its actual dispatch was inside the measured window. `scheduledInWindow` records where its intended slot fell. Keep HTTP return time and outcome independently. `acknowledgedBeforeCutoff` identifies successful replies received within the window. Some requests dispatched in the window may be acknowledged during drain. Require both `ok` and `movementAccepted` on the reply. Find the first change from the preceding authorized position for that actor with the same [input epoch and movement intent](../../docs/projects/player-movement-input-tech-design.md). A stream update can arrive before the reply. Skip pending movement, retaining the position so motion on an earlier route cannot count again on a stationary handoff. While walking, require the new action, its binding and a nonempty confirmed route to agree. A changed position during preparation may belong to the outgoing walk. From dispatch, `firstStreamWalkMs` records the first such binding and `firstStreamRouteMs` the first nonempty matching route observed through the first position change. A short walk may finish before either is observed. Neither measures rendering. After completion, require an idle actor on the selected surface at the requested point. End the association at the actor's next dispatched move or at the measured cutoff. Omit an ambiguous or missing match from the distribution and count it explicitly. The same actor may still be following a previous route. Record dispatches, successful replies, matched and unmatched positions, stream disconnects, and per-player updates and bytes. Report count, p50, mean, p95, p99 and worst for each measured latency.
- Read the runner's `activity` evidence. The final saved clock, roster placements and selected speech or combat receipts come from one repeatable-read PostgreSQL snapshot. A higher `world_head.revision` proves a new committed prefix. For ordered movement, compare saved player placements with the earlier cut and use the signed stream to correlate individual inputs. Movement has no per-input durable receipt. For speech and combat, `durableBeforeShutdown` marks a receipt found in the snapshot and `savedAccepted` records its accepted or refused result. Leave the ordinary one-second save schedule in effect. Record timestamps, save failures, earlier available cuts and whether the server was still running at the final read after drain. The read gives no exact commit time for a movement. [Ordinary save schedule](../../native/game-server/src/live_save.rs) · [Transactional save](../../native/game-server/src/store/write.rs)
- Use each actor's saved placement changes and native animal behavior changes to count activity. Membership and passive history entries do not establish that an actor moved. Compare initial and final counts and the saved placement revisions captured at the end of warmup and 30 seconds before the end of a five-minute run. A placement revision can advance even when the route returns to its starting point. The report identifies actors whose placement advanced after the last saved cut, which is near the end in five-minute runs. Record failures and who actually acted. The saved roster measures population, and saved changes measure activity.

Extract the observations and movement latency distribution from a completed run using `jq`:

```sh
jq '{progress, health, coverage, speech, activity,
     players: [.players[]? | {actorId, measured, measuredPatchFrames, streamObservedPositionChange, stream}]}' "$RUN/result.json"

jq '
  def distribution:
    sort as $s | length as $n |
    if $n == 0 then {count: 0}
    else {count: $n, p50: $s[(($n * 0.50 | ceil) - 1)],
          average: (add / $n), p95: $s[(($n * 0.95 | ceil) - 1)],
          p99: $s[(($n * 0.99 | ceil) - 1)], worst: $s[-1]} end;
  [.players[]?.commands[] | select(.measured and .ok)] as $moves |
  {accepted: ($moves | length),
   acknowledgedBeforeCutoff: ($moves | map(select(.acknowledgedBeforeCutoff)) | length),
   missingConfirmedStreamMovement: ($moves | map(select(.firstStreamMovementMs == null)) | length),
   commandResponseMs: ($moves | map(.commandResponseMs) | distribution),
   matchedStreamMovementMs: ($moves | map(.firstStreamMovementMs // empty) | distribution)}
' "$RUN/result.json"
```

## Unreal presentation

The scripted authorized streams measure when the test client first receives a changed position. Use a packaged Unreal client on an approved device to measure rendered movement. For a presentation companion, replace one scripted controller with that client on the same disposable opening. Align the offered workload and verify the active controllers, authorized positions and first displayed motion. Run this separately from clean server CPU measurements. The former [browser game capture](https://github.com/Macrofold/OpenLegend/blob/48c553fa6974cae576294902a441e828f9b61f8a/scripts/performance/profile-browser.mjs) is retained in Git with its historical reports. [Native acceptance](../../docs/projects/unreal-gameplay-requests-tech-design.md#delivery-and-acceptance)

## Periodic recovery comparison

Use the [SL11 paired plan](../../docs/projects/world-recovery-tech-design.md#periodic-export-experiment) on the managed standard worker with the same signed one-player Main workload, held loopback provider and pinned driver. Use each revision’s own server, dependencies and release generator. Apply identical caller fixes to both arms and isolate scheduling on the same movement and speech contracts. Rehearse with 8 seconds first. Only 750 seconds covers two default opportunities. Use a new output directory per invocation.

```sh
node --import tsx scripts/performance/witness-sustained.ts recovery 1 750 "$NEW_OUTPUT" \
  "$RUST_SERVER" "$LANGUAGE_DIR" "$DRIVER_ARCHIVE" "$ARM"
```

Set `ARM` to `on` for default scheduling on the historical build, `off` to disable it through that same build’s signed settings route, and `removed` for the build without scheduling. Check `initialRecovery`, `recovery.final`, `coverage`, `recovery.filesComplete`, `recovery.clockCovered` and `recovery.resourceSamplesComplete`. The long case requires no observed pause and signed progress covering at least 600 seconds at the configured rate. Progress bounds do not measure exact running time. After the last resource sample, the runner reads the catalog while the signed stream still holds control. It checks policy and file digests outside the measured window. It expects two claimed and published files in the long enabled case and none otherwise. The existing process collector adds live and waited child ticks once, checks stable case membership and keeps the driver and PostgreSQL separate. This case allows only the server’s own `checkpoint-file` children. Complete samples alone do not verify attribution of every exited child. Keep CPU qualification open until independently corroborated by exclusive cumulative accounting.

`recovery.files` records observed directory and manifest times in Unix milliseconds. Compare the same offsets in both controls. The sequence counts committed capture claims on this empty target. Pre-claim deferrals, exact writer acquisition and rotation completion are unobserved. Directory times alone cannot qualify those intervals or prove restoration. Report them as unavailable and keep the whole-window results separate.

## Server and PostgreSQL CPU and memory

Use the runner's `resources` evidence when the managed Linux worker supplies separate counters for the entire Rust process and the exclusive PostgreSQL cluster. The worker sets `OPENLEGEND_JOB_POSTGRES_OWNERSHIP` to its PostgreSQL ownership receipt. The runner checks the source and database receipts against the supervisor's case and actual loopback endpoint before enabling resource accounting. Without valid ownership it reports resource accounting unavailable and still collects connected gameplay evidence. Take resource cuts at the same measured start and end used for the workload so the deltas cover steady play. Each sample records both its scheduled and observed time. Missed or failed cuts stay visible. Only calculate the whole-window CPU figures when both boundary samples exist. Count the Rust process and every thread once. Keep the load generator, Unreal client and provider counters separate. An individually disposable database in a shared PostgreSQL cluster is sufficient for correctness rehearsal, while exclusive PostgreSQL CPU requires an independently owned cluster. Neither a single backend PID nor SQL statement durations cover cluster CPU. [Worker resource controls](../../docs/maintainers/performance-profiling.md#stand-alone-rust-campaigns)

On a Linux worker with separate, verified cgroup v2 ownership for the game server and PostgreSQL, read both groups at the boundaries and at the same cadence throughout the measurement. If the case's group includes both the driver and server, use whole-process server counters from the existing worker collector instead of the shared group. Once per second is enough to label a sampled peak, with the cadence reported. Retain server RSS from `/proc/$SERVER_PID/status` alongside the PostgreSQL group's `memory.current`, matching the existing collector's scopes. For optional separate-group samples, use the following reads with the actual task-owned paths and PID:

```sh
awk '$1 == "usage_usec" { print $2 }' "$SERVER_CGROUP/cpu.stat"
awk '$1 == "usage_usec" { print $2 }' "$POSTGRES_CGROUP/cpu.stat"
awk '$1 == "VmRSS:" { print $2 * 1024 }' "/proc/$SERVER_PID/status"
cat "$POSTGRES_CGROUP/memory.current"
```

For the built-in sampler, divide the server’s `application.cpuTicks` delta by `resources.ticksPerSecond`, and the `postgres.cpuMicroseconds` delta by one million. Divide each resulting CPU-second count by the actual wall seconds between these samples, then multiply by 100. This expresses usage as a percentage of one logical core. For memory, report start, end and the sampled peak of both scopes. Add values from the same timestamp for simultaneous memory, keeping server RSS and PostgreSQL group memory labeled, because group memory can include charged file cache. Report engine memory reservation peaks separately from operating-system memory. Keep setup, warmup, shutdown, and whole-process lifetime resource summaries out of the five-minute figures. [Resource definitions](../../docs/performance/measurement.md#reporting-results)

```sh
jq '
  . as $run | .resources as $r | $r.samples as $s |
  if ($s | length) < 2 or $s[0].scheduledAt != $run.start or $s[-1].scheduledAt != $run.end
    or $run.progress.earlyClientEnd then null
  else (($s[-1].at - $s[0].at) / 1000) as $wall |
  {sampleCount: ($s | length), actualSampledSeconds: $wall,
   serverPercentOfOneCore: (100 * ($s[-1].application.cpuTicks - $s[0].application.cpuTicks) / $r.ticksPerSecond / $wall),
   postgresPercentOfOneCore: (100 * ($s[-1].postgres.cpuMicroseconds - $s[0].postgres.cpuMicroseconds) / 1000000 / $wall),
   serverSampledPeakBytes: ($s | map(.application.rss) | max),
   postgresSampledPeakBytes: ($s | map(.postgres.memoryBytes) | max),
   concurrentSampledPeakBytes: ($s | map(.concurrentServerPostgresBytes) | max)}
  end
' "$RUN/result.json"
```
