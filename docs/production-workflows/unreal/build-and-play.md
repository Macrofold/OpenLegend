# Build, play and diagnose

## Choose the shortest useful check

First [choose where to run the check](../../../.agents/rules/verification.md#choose-the-execution-location) and [reuse the working build and setup](../../../.agents/rules/verification.md#reuse-the-working-build-and-setup). A Rust-only fix with an unchanged client contract usually needs just the rebuilt server and a compatible package. Check the server, origin, world and connection first if sign-in fails.

- **Compile a client edit.** Follow the [native Editor commands](../../projects/unreal-engine-5-9-upgrade-tech-design.md#32-make-the-smallest-engine-only-candidate) for working-tree C++ and modular linkage. Match the installed release, SDK and target. Keep editor dependencies out of the [game module](../../../apps/unreal/Source/OpenLegend/OpenLegend.Build.cs). A packaged link can succeed while a modular Editor link fails. Where [Live Coding](https://dev.epicgames.com/documentation/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?lang=en-US) is available, recreate instances before judging defaults changed in a C++ constructor.
- **See a change to the look.** The [look kit](../../../apps/unreal/tools/look/README.md) remakes an edited shader or material in minutes and photographs or times it from fixed views.
- **Exercise a package.** Use the [build recipe](../../../apps/unreal/README.md#build-the-first-slice) from a checkout matching the committed inputs. `--revision` selects committed project files and defaults to `HEAD`. The recipe runs from the current checkout. Commit the client changes you intend to exercise before packaging. Use fresh external output paths. The default is Shipping. Choose `--development --without-art` for geometry and connection checks or `--development` for actual art, UI and motion against disposable Main. Shipping and hosted access have [separate checks](../../projects/unreal-engine-5-9-upgrade-tech-design.md#33-qualify-packaged-play-for-release).
- **Find the first failing stage.** Inspect `art-import.log` for full-art imports and `build.log` for compilation, cook and packaging. In `receipt.json` check `sourceCommit` for the staged project and `recipeSha256` for the local packaging script. Match the outcome, engine, target, configuration, art release where used and executable to the intended check. A cook converts content for the target. Even after a successful import and cook, check the packaged runtime log for missing references and GPU kernels that fail on the target device.

## Verify play

Follow [background playtests](../../../.agents/rules/verification.md#background-unreal-playtests). On Mac, default to the [driver](../../../apps/unreal/README.md#background-mac-gameplay-checks) with a compatible Development app from `package/Mac/`. Match the connection port, world ID and, for Main, the artwork index. Inspect a frame before choosing coordinates and another after the expected change. For a state change, check the permitted result from Rust too.

Reproduce the changed action and a nearby case that should still work. After a camera fix, for example, repeat the walk with explicit camera presets, angle lock, picking and permission-limited reveal. Record the build, scene, settings, result and anything unverified with the owning task.

## Diagnose a wait

For timing, use the [approved measurement setup](../../../.agents/rules/verification.md#choose-the-execution-location). Match device, settings, route, observer, art and server workload. Measure sustained frame rate over the route without a test frame cap, image capture or concurrent build. Report screenshot readings separately. Compare an uninstrumented run, a short Development trace and the same interaction again without tracing.

- **Click to visible outcome.** Separate input, request, Rust admission, publication, receipt and the frame that displayed it. Use [both sides of the interaction](../../projects/unreal-engine-5-migration-tech-design.md#run-book-and-acceptance-evidence) before blaming rendering.
- **Slow frame.** In Timing Insights select the offending interval. Follow waits to the work that released them across Game, Render, RHI and GPU tracks. For a menu, use [Slate Insights](https://dev.epicgames.com/documentation/unreal-engine/slate-insights-in-unreal-engine) where available. Add the `slate` trace channel for that capture and inspect which widget triggered repeated layout or paint.
- **First encounter.** Compare cold and warm passes. Check the actual Zen cache location in `LogDerivedDataCache`. Disabling a shared cache can leave local data warm. On Windows D3D12 correlate an actual pipeline cache miss with the material before adding precaching.
- **Growing memory.** Separate retained display objects from asset residency. Use [Mac stop conditions](../../../apps/unreal/README.md#mac-profiling) even when idle. In 5.9 Memory Insights, several actors can reference the same package. Count the underlying allocations once.

The [diagnostic recipes and field reports](../../../research/unreal-engine-5-9-capabilities-and-workflows.md#diagnose-a-stall-in-the-packaged-game) cover trace channels, cache isolation and pipeline diagnostics. Editor hitches and traced timings alone cannot establish a packaged regression.
