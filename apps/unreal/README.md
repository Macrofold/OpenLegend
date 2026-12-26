# Open Legend Unreal player

The [MIT license](LICENSE) covers independently authored Open Legend client code, configuration and build recipes here. Unreal Engine, dependencies and artwork retain their own terms. The client uses the public gameplay interface of the separately operated AGPL Rust game server. See [project licensing](../../LICENSING.md#unreal-desktop-client).

Start with the [Unreal workflows](../../docs/production-workflows/unreal/README.md) for client changes, editor tools, art and diagnosis. The player’s camera modes share one permitted scene. The client submits intentions and automatically reconciles their outcomes. Rust retains the authoritative clock, access, movement, hearing, decisions and saves.

[Character voices](../../docs/hearing-and-speech.md#live-desktop-voices) read new speech, including your own. English voices installed on Mac or Windows work without a voice API key or prerecorded dialogue. **Settings & help → Appearance & reading → Character voices** separates online listening from permission to send your dialogue to ElevenLabs. When online voices are unavailable, the device takes over. Choose **Voice volume** for Off, Quiet, Normal (default) or Loud. Use **Stop playback** or Shift + V in the world to skip current and waiting lines. Words above the speaker and Journal events stay available without sound. The server’s usual requirements for sending dialogue still apply.

In developer builds or with world operator access, use the lock beside the clock to hold the displayed hour and daylight. The arrows move the preview one hour and lock it. Unlock to follow the live clock again. Gameplay and the world clock continue during the preview.

## Build the first slice

**Use stock Unreal Engine 5.9.0 for development.** The [Mac Metal leak](../../docs/maintainers/unreal-engine-5-migration.md#mac-memory-growth) blocks release. Follow the [Mac precautions for play and memory profiling](#mac-profiling). [Mac and Windows qualification](../../docs/maintainers/unreal-engine-5-migration.md#unreal-engine-59-upgrade) remains open. Run the 5.8.4 control from the [frozen base](../../docs/maintainers/unreal-engine-5-migration.md#independent-migration-evidence) with its own engine installation and checkout separate from 5.9. The packaging script and asset CLI run from the current checkout. The 5.9 recipe rejects a `--revision` whose project targets another engine series.

Use native Apple Silicon or Windows x64 with the matching SDK. Follow the [5.9 build sequence](../../docs/projects/unreal-engine-5-9-upgrade-tech-design.md#32-make-the-smallest-engine-only-candidate) for compiler selection, modular Editor and packaged builds. Check the release channel, `Engine/Build/Build.version` and startup log against [Epic's release](../../docs/projects/unreal-engine-5-9-upstream-evidence.md#release-build-and-production). The recipe checks the version numbers, which previews can share. An unattended cook requires the built Editor, Automation Tool and engine content. Keep the inputs and approved target devices recorded under [UE01](../../docs/maintainers/unreal-engine-5-migration.md).

Configure the trusted world origin and world ID in the external build staging configuration. For development only, use `-OpenLegendOrigin=http://127.0.0.1:PORT -OpenLegendWorld=WORLD_ID` with the Rust server's explicit local development authentication. Hosted sign-in opens the system browser. The desktop session has its own credential.

The [unattended build recipe](tools/package.py) stages the committed client in an external directory and records the build receipt. Run it with native Python 3.11 or later and a fresh external destination. The recipe uses [`hashlib.file_digest`](https://docs.python.org/3/library/hashlib.html#hashlib.file_digest) before Unreal starts. For builds with artwork, run `python3 -m pip install "fonttools[woff]" Pillow numpy` for the released Gelasio and Figtree menu fonts and the terrain survey. The recipe draws the bundled world's cold and lit campfire once using headless Chrome or Playwright Chromium (`pnpm exec playwright install chromium`). The packaged game reads the resulting textures. The 5.9 artwork import runs the Editor with rendering enabled to check shader errors before saving generated materials. A build machine needs a working graphics backend even for unattended full-art imports.

Before running the packaging command, follow the [build reuse rule](../../.agents/rules/verification.md#reuse-the-working-build-and-setup). Run the recipe from the revision you want to build. In `receipt.json`, `sourceCommit` identifies the staged project and `recipeSha256` identifies the local packaging script. The recipe disables Git’s automatic line-ending conversion for the archive without changing your checkout settings.

For separate cache directories and a per-build compiler limit on Mac, prefix the candidate command with `env UE_ZenDataPath="$CACHE_DIR" UnrealBuildTool_BuildConfiguration__MaxParallelActions=3`. Use an absolute, writable cache directory outside the checkout. Windows uses `UE-ZenDataPath`. Reuse the directory for the same engine and check the resolved settings in the build log. Omitting the variables leaves Unreal’s defaults in effect.

```sh
python3 apps/unreal/tools/package.py --engine /path/to/UnrealEngine \
  --output /path/to/new/build-directory \
  --origin https://world.example.org --world my-world
```

Agents must follow the [background playtest rules](../../.agents/rules/verification.md#background-unreal-playtests). The default local path is [offscreen Mac Development](#background-mac-gameplay-checks).

For manual play, use the Mac app or Windows executable listed in `receipt.json` with `-windowed`. The packaged executable also requests windowed mode before Unreal reads saved display settings. Run the [existing Rust server](../../README.md#run-the-stand-alone-rust-server) separately for the selected world. Use WASD to walk and X to switch cameras. Lock camera angle holds the direction you chose while the character turns and walks. Left-click a target to inspect it or open ground to walk there. Briefly right-click a target for its actions. Hold the right mouse button and drag to look around. Drag right to look right and up to look up. Use the bottom bar, C or I for Character and Inventory. J opens Journal, M opens Map and K opens Crafting. Shift+S opens Speak, Shift+A opens Act, and Shift+T toggles combat mode. The reader also links to Notes and Events. The campfire opens the **Game menu** for nearby people and objects, actions, camera controls and sign-out. Administrators can pause or resume the world there. The world keeps running while the window is unfocused or disconnected. Escape closes the current window or opens the Game menu from the world. The [migration tracker](../../docs/maintainers/unreal-engine-5-migration.md) lists retained gameplay work and later platform qualification.

On Mac, the packaged player uses the display’s native backing scale. At 2×, launch with `-windowed -ResX=2560 -ResY=1600` for a 1280 × 800 logical viewport. For a 1× comparison, use `-windowed -nohighdpi -ResX=1280 -ResY=800`.

The package recipe imports the selected people, animals, tools, resources, camp objects, movement clips, woodland scenery and parchment map from the exact development artwork release. The player interface uses the released campfire seal, button artwork, silver and gold icons, fonts, item and character portraits, and 19 selectable character frames. Choose a frame in **Character** and the same choice appears while walking. Unreal places the scenery at the public positions sent by Rust and shades the ground with the colors on the installed map. Mike uses his existing full-body illustration as a temporary camera-facing stand-in. Ada and Mara use their selected character-sheet models. Tavin Vale, Kest and Orin use their existing released game models. The package includes art notices. The build receipt identifies the release and selected input hashes. For the full inventory, including item images and portraits, follow the [recipe](tools/package.py) against the [locked release](../../assets/locks/development.json). Rust must publish the matching permitted release and appearance. Other appearances use the existing geometry fallback. Use `--without-art` for a local geometry diagnostic.

Each ground click moves the ring immediately. Your character heads toward it once Rust confirms the route. If Rust refuses the new destination, an earlier accepted walk can continue. Press Space with the world focused, choose Stop or use WASD to interrupt a walk. Clicking, steering and Stop share one [order](../../docs/projects/player-movement-input-tech-design.md). Work and attacks keep their own Stop targets. A delayed reply to an earlier click leaves the newer destination alone. [Movement contract](../../docs/projects/unreal-engine-5-migration-movement.md#ground-click-movement)

Hosted sign-in uses the OS credential vault. Local development sign-in stays in memory and skips the vault, including during sign-out and session rejection. A temporary loss of the world hides the Game menu. Ending the session closes it.

Requests dispatch immediately. Ordinary commands, chat, stopping work, trades, ending offers and Journal edits retain their separate recovery slots in process memory. After a lost response or same-process reconnect, Unreal uses current state and automatically checks exact outcomes when needed. Movement uses the current authorized view and needs no receipt lookup. One player receipt lookup runs at a time, with retries at 1.5, 3, 6, 12, 24 and then 30 seconds. Unavailable access suspends lookup until a fresh eligible scope. The permitted reply stream normally settles acknowledged jobs. A lost acknowledgement, a job outside the recent list, or an unavailable job section triggers an exact receipt read. A pending optional snapshot can finish before checking an already acknowledged job. **Cancel reply** remains deliberate, and **Retry reply** requires a confirmed failure and control of the original speaker with **Manage access**.

A full client restart discards pending request identities. Unreal reads the current world, inventory, offers and permitted recent reply statuses from Rust. Expanding **Recent replies** reads a page of permitted active jobs, with more pages available on demand. The first page refreshes on a recent-job change while the disclosure is open, and later pages stay in place while the player reads. **Cancel reply** and **Retry reply** apply to the original submission. Map and note screens check missing replies automatically. The session checks a pending scenario restart even when its menu is closed. See the [gameplay I/O design](../../docs/projects/gameplay-io-isolation-tech-design.md#client).

The session keeps unsent speech, action, note and nickname edits across editor close, recreation and transport reconnect. [One known exception](../../docs/maintainers/unreal-engine-5-migration.md#background-mac-play) affects Speak on both tested engines. After reconnecting as an observer, opening the menu to retake control can lose the draft. An accepted send clears its exact submitted text, and later edits stay available. Reopening notes and nicknames reads current server state before enabling Save and retains revision conflicts. Real private-owner or timeline loss and application exit discard those drafts. Ordinary nickname edits take effect when Rust accepts them. Explicit **Save Knowledge** keeps its durable completion guarantee.

OpenLegend camera, input and interface preferences update memory immediately and share one background writer for `Saved/OpenLegendPreferences.json`. The writer coalesces changes, has at most one file write in flight, and atomically replaces the file. Camera gestures keep their existing settling timer before snapshot creation. Startup reads cannot replace newer choices; shutdown does not wait, and an unsuccessful save leaves the live choice intact. These are device-wide preferences, separate from credentials and private drafts. Unreal-owned graphics settings retain `UGameUserSettings`. The previous OpenLegend INI keys are no longer read or written; development preferences are not migrated.

The background driver creates its own profile. For manual Mac comparisons, check the signed app’s bundle ID and create a fresh profile **inside its sandbox**. For example, after the first launch, use a new subdirectory of `~/Library/Containers/<bundle-id>/Data/tmp/`. Pass its absolute path in `-UserDir=` and put any `-abslog=` there too. Reuse the profile only for the same comparison leg. A directory in `/private/tmp` outside the container prevented the packaged client from saving preferences.

## Main outdoor art

For changes to the outdoor recipe or its tools, follow the [landscape workflow](../../docs/production-workflows/unreal/landscapes.md) to check the affected scripts and compare the result in play.

Use the ordinary game entry point and [Main creation](../../docs/worlds/base/first-playable-layout.md). A fresh Main adds the new understory placements. Reopening a save keeps its trees and undergrowth in place and uses the new meshes and materials. The game release still selects the people, foliage meshes, ground paint and props. [Outdoor art](../../packages/domain/src/worlds/base/outdoor-art.json) binds the extra meshes, tree crowns, stone, timber and scanned maps. The importer fetches 18 public 2K maps through the separate [material index](../../assets/locks/outdoor-materials.json) at cook time. A Development cook can take `--outdoor-source /absolute/workspace` for the identical 17 JPEGs and one RGBA PNG in their indexed paths. It checks the byte length and SHA-256 on the staged copies. The build receipt identifies the input path used and both release references. See the [source manifest and play record](../../art-direction/studies/2026-12-17-main-outdoors/README.md).

The [ground bake](tools/render_world_art.cjs) uses the opening seed and the selected grass, forest floor and rock normals. It integrates nearby slopes to estimate relative height for each scan, then packs those three masks with a fourth for broad areas of ground cover. The [terrain material](tools/OutdoorSurface.ush) varies scan offsets across the walkable ground. It uses the same coordinates and weights for each scan's colour, relief and surface properties. The blend texture and the long bends in the ground cover share a wrapping sampler to stay within the Metal SM5 limit. For soil and fine grain, the material calculates height and slope at four scales from world position. It fades each scale as its features become too small to resolve. These heights affect only the rendered surface. At close range the material brings out small features in the forest-floor scan by comparing each sample with the same spot two mip levels coarser. It also strengthens the scanned normals. The ground area covered by each pixel controls the fade, so both effects work across camera modes.

At each public map change, the client places instanced scenery clear of structure surfaces, box groups and panels. It derives visible rock faces from the original solid boxes and keeps those boxes for movement, cover, picking and camera tests. On [bedded outcrops](Source/OpenLegend/Private/OpenLegendOutcrop.cpp) a measured rock profile spans adjoining solids. The centre of each landing stays at support height. Its edge can fall up to 14.5 cm or rise toward a taller neighbour. The private build samples a [cliff scan](tools/prepare_relief.py) across each run. The combined cut recedes up to 19.8 cm per horizontal axis at the corners. The client's own lit character sheet disappears when a close obstruction brings the camera within 110 cm of the sheet centre.

The [river mesh](Source/OpenLegend/Private/OpenLegendRiver.cpp) follows the public terrain supports. The [bed material](tools/OutdoorSurface.ush) uses the distance to each shore and the walkable liquid mask for silt, wet gravel and the shallow bar. The [water material](tools/RiverSurface.ush) uses Unreal Single Layer Water. Its surface sits 5 cm above the original support. The recipe selects the flowing terrain. The direction follows both banks through connected shallows. The separate pool has no such current. Wind, current and visible wading steps stop on pause or reduced motion. The original supports still own camera and pointer queries. The visible bed and water add no collision, navigation or resources.

The recipe also places a [visual horizon](Source/OpenLegend/Private/OpenLegendHorizon.cpp) beyond the tree border. The [cook](tools/prepare_relief.py) downloads the Environment Agency’s 2022 ground survey and checks the source rasters and cropped heights against the [recipe](../../packages/domain/src/worlds/base/outdoor-art.json). It tries each survey file up to four times, because that server sometimes drops a transfer or briefly answers 404. For offline Development terrain preparation, pass `--relief-source DIRECTORY` containing `NY2010.zip`, `NY2015.zip`, `NY2510.zip` and `NY2515.zip`. The game reads the packaged crop, fitted to the map edge and channel outlets. The private build also places scanned limestone faces. The near hills and cliff cast shadows. The separate skyline begins at their shared outer rim and skips shadow casting. Woodland and fallen stone follow the triangles of the hills, thinning over rock faces and toward the far ridge. The low meadow and remote tree bands skip shadows. Nearby trees, stone and shrubs cast them. None of this scenery contributes collision.

At the first connected shallow crossing by the western outcrops, [stone shelves](Source/OpenLegend/Private/OpenLegendShelves.cpp) take the place of the largest loose boulders. The grass roots use the visible bank height. Staggered tufts grow shorter on the tread and thin toward wet gravel. The standard cook builds birch and broadleaf shoots from the released wood and uses a masked fir texture for conifers. Only the original solid sections participate in camera and pointer queries. The shoulder camera starts 2.88 m back with a downward pitch of two degrees. The perspective shoulder view can tilt up nine degrees to see the sky. Orthographic views stay angled down when switching or restoring a saved pose. Obstructions still shorten the perspective camera arm.

For the private Main comparison, add `--woodland-source /absolute/path/to/meadow` to a full-art Development build. The [world art recipe](../../packages/domain/src/worlds/base/outdoor-art.json) pins the complete inventory. Follow the [source record and build instructions](../../art-direction/studies/2026-12-17-main-outdoors/README.md#scanned-meadow-and-cliffs) to restore all 47 models. The cook selects 18 of the 23 tree forms and all 24 ground models. Each of the four families chooses a set by planted height and a model by root position, including in the far woods. The original playable wood stays hidden for camera and pointer traces. Replacement foliage in front of a character preserves the original tree's see-through behavior. The scanned meadow, shrubs and rock faces have no collision or navigation role. A build using this private input cannot be shipped through this tool.

The existing displayed hour controls direct sun, cooler night light, sky fill, clouds, horizon mist and wet highlights. With landscape art active the sun illuminates a movable volumetric cloud layer in the built-in sky atmosphere. The skylight uses a tinted neutral cube. The water pass requests full-resolution screen space reflections where supported. Offscreen objects cannot appear through that path. The camera uses fixed exposure, temporal antialiasing at native resolution and ambient occlusion. The sun requests five conventional shadow cascades out to 156 m, contact shadows and stronger scattering through morning and evening mist. Detailed raises the near cascade resolution limit to 4096. Lower shadow settings reduce cost. Nanite, dynamic global illumination and general scene reflections remain disabled. Only the clock controls described above preview a different hour.

The full-art package builds the [stone hearth and split logs](tools/hearth.py) in both states. A visible, lit hearth adds [flame, smoke and sparks](tools/FireVolume.ush) and glowing coals. Up to eight nearby visible fires cast [local light](Source/OpenLegend/Private/OpenLegendSceneMotion.cpp). Pause and reduced motion hold the animation and flicker still. The simulation owns ignition, fuel and extinguishing.

People who fell trees, break rock, dig clay or use a workshop piece [move, throw chips and can be heard](Source/OpenLegend/Private/OpenLegendSceneWork.cpp) while the server says that their work is under way. The full-art package makes the [sounds](tools/work_sounds.py), the [stumps, felled trunks, chips and hand tools](tools/felled.py) and the [dust](tools/DustPuff.ush) from our own scripts. The world’s [art recipe](../../packages/domain/src/worlds/base/outdoor-art.json) lists under `work` which target and tool give which movement, sound, chips and caption. Add new kinds of work there. **Effects volume** sits below Voice volume. It starts at Normal, and Off keeps the captions. Reduced motion holds the working pose, leaves chips lying still and drops the dust.

## Background Mac gameplay checks

The default [playtest driver](tools/playtest-mac.py) needs a trusted **Mac Development** package with matching playtest code and a disposable [local server](#optional-local-mac-smoke-check). Check for an [existing client](#mac-profiling) first. Use the server’s world ID. Set `--port` to the server port for direct play or the relay port when [simulating a lost acknowledgement](../../docs/projects/unreal-engine-5-9-upgrade-tech-design.md#33-qualify-packaged-play-for-release). Start in a fresh private output directory outside the checkout. Frames and the exit log can contain private gameplay.

On Mike’s Mac, look for a compatible copy under `~/Library/Application Support/OpenLegend/Playtests/`. Check its `README.txt` for the source, cooked content and executable hash before reuse. A rebuilt executable needs its own identity even when the original cook is unchanged.

```sh
driver="$PWD/apps/unreal/tools/playtest-mac.py"
cd "$(mktemp -d)" || exit
python3 -B "$driver" /path/to/package/Mac/OpenLegend.app --port 3210 --world ue-preview --width 960 --height 600
```

The driver clones the app, sets macOS to prohibit activation, signs that copy locally and launches with offscreen Metal and a private clipboard and profile. It verifies the executable, PID and requested viewport size and waits for a game window without a native handle before accepting input. Never open the app directly on Mike’s desktop, even if already installed. That starts a normal game window. The original package stays unchanged. The driver sends one event per frame over an inherited socket. There is no listening port or gameplay API. Editor and Shipping builds omit the hook.

Enter commands one per line or pipe them to standard input. Use `frame` to see where the controls actually are. Use whole pixels at 100% scale. At 960 × 600 the top left is `0 0` and the bottom right is `959 599`. Omit the two size flags for the default 1920 × 1080.

```text
frame welcome.png
click 480 340
wait 1
frame world.png
press I
frame inventory.png
quit
```

The example assumes a centered Sign in button at the compact size. Wait for it to appear before clicking. Use `move X Y`, `right X Y`, `double X Y` and `scroll DELTA` for hover, context menus, double-clicks and wheel input. Drag with `move`, `down LeftMouseButton`, one or more moves and `up LeftMouseButton`. Hold a key with `down W` and release with `up W`. Use Unreal key names and `text words to type` for a focused field. Modifier keys are rejected. A menu control can check the action. Verifying the shortcut needs equivalent modifier support in an isolated setup. An `ok` acknowledges dispatch. Check the next frame and server outcome for the result. Wait for asynchronous UI changes as needed. `quit` or end of input exits and saves `playtest.log`. The driver removes the temporary copy and profile.

For a short gameplay recording, use `raw path/to/0001.bgra` with a new path for each frame. It captures the same game viewport as `frame` but skips PNG compression. The file contains tightly packed BGRA8 pixels in row order at the requested size. A single 3840 × 2160 frame takes 33,177,600 bytes. Use an external workspace with sufficient room and retain the timestamps for playback. Readback still stalls the game.

Use `focus off` and `focus on` to simulate leaving and returning to the game inside Slate. For example, hold W, send `focus off`, release W, then send `focus on`. Check that walking stopped and only a new press starts it again. The Mac application stays in the background.

Audio is disabled by default. With the stock 5.9 Mac Development build, add `--offline-audio` to run the Unreal mixer without a hardware output device. Check the non-realtime device in `playtest.log` and inspect the wave indicator during an accepted line. This can establish sample consumption and cancellation. It cannot establish actual speaker timing, loudness or voice quality.

This exercises Unreal's normal UI routing, game and local network at a 15 fps cap. It does not qualify physical devices, modifier chords, native focus, sound, display scaling, Metal presentation or performance. Keep those [release checks](../../docs/projects/unreal-engine-5-9-upgrade-tech-design.md#33-qualify-packaged-play-for-release) separate. For unsupported actions, follow the [isolated alternatives](../../.agents/rules/verification.md#background-unreal-playtests). Never switch to desktop input.

## Local Mac launcher

For manual play only, use [the standalone launcher](tools/play-local-mac.sh) with the packaged Mac app, trusted release directory, Rust server executable and world ID. Set `OPEN_LEGEND_DATABASE_URL`, `OPEN_LEGEND_DATA_DIR` and `PORT` for that local world. To offer **Restart scenario** in the Escape menu, set `OPEN_LEGEND_CREATION_OPENING_SHA256` to the reviewed release's published opening digest. Restart asks for confirmation, then opens the selected start running and keeps the prior world as **Before last load** for [stopped recovery](../../docs/save-and-load.md#loading-as-an-authority-transition). Named recovery points belong to World operations.

The packaged game starts in a regular window. Debug and Development games show Unreal’s FPS and frame-time counter when the local player starts.

The Mac launcher fits the window to the main display using backing pixels. It defaults to 1920 × 1080. A saved size can restore a larger window when displays change. Use `OPEN_LEGEND_WINDOW_SIZE=1920x1080` to override it for one launch while [Mac memory growth](../../docs/maintainers/unreal-engine-5-migration.md#mac-memory-growth) remains open. To save that size for one monitor, use `defaults write org.openlegend.launcher WindowSizesByDisplay -dict-add "$display_uuid" 1920x1080` with that display’s Core Graphics UUID.

The launcher loads `.env` for the configured AI services and defaults to $10 for the current game launch. Closing the app drains the dedicated server and ends that allowance. Switching windows or restarting the scenario keeps the same balance. [Local AI setup](../../docs/live-ai-setup.md)

### Low graphics mode

**Historical 4K configuration.** Keep 4K out of ordinary play and migration checks until [UE08](../../docs/maintainers/unreal-engine-5-migration.md#mac-memory-growth) qualifies it. These settings reduce scene work while the window still uses 4K display buffers. They cannot fix the Metal leak.

The Development recipe uses `OPEN_LEGEND_WINDOW_SIZE=3840x2160` and the following console commands in order. The interface stays at 4K and the 3D scene renders at 1920 × 1080. Artwork, animation and nearby shadows remain visible. Maximizing the window can increase the render resolution at the same percentage.

```text
r.ScreenPercentage 50
sg.ShadowQuality 1
r.AmbientOcclusionLevels 0
Slate.AllowBackgroundBlurWidgets 0
r.Shadow.CSM.MaxCascades 2
r.Shadow.MaxCSMResolution 2048
r.Shadow.DistanceScale 0.25
r.Shadow.CSM.TransitionScale 0.8
t.MaxFPS 60
```

The graphics commands apply to the current Unreal session and leave the launcher's AI configuration and budget unchanged. If the frame rate drops, `stat unit` shows total frame time and GPU time separately.

The [geometry smoke world](#optional-local-mac-smoke-check) and the `--without-art` package option are separate diagnostics. Use them when the playtest calls for placeholder shapes.

### Mac profiling

Run one local Unreal client at a time, including across different package paths. Check running processes read-only. Reuse a compatible background session you started, or close only your own client and confirm it exited before starting the next. If someone else’s client is running, leave it alone and defer the check. For gameplay checks, a macOS memory warning alone is not a reason to quit. Close the client if memory pressure prevents the check or makes the Mac unsafe to use. An FPS cap can slow accumulation if it reduces the number of frames presented. It cannot release memory already held.

**When profiling memory**, start only with normal memory pressure and stable swap. The [stock 5.9.0 package retained drawables at 1080p while idle](../../docs/maintainers/unreal-engine-5-migration.md#independent-migration-evidence). For the [5.9 comparison](../../docs/projects/unreal-engine-5-9-upgrade-tech-design.md#4-experiments-and-decision-rule), start at ordinary window size and 100% scene scale. Record footprint, Metal memory, retained drawables, pressure and swap at fixed intervals. Close the client immediately for continued growth, worsening pressure or swap, or other unsafe conditions. Limit the initial observation to 20 minutes after warm-up. Leave 4K and [`-MetalIntermediateBackBuffer`](../../docs/projects/unreal-engine-5-9-upstream-evidence.md#mac-metal-presentation) out of this check.

For a diagnostic sample, use `heap -s --noContent "$pid"` on the verified client PID and read the `CAMetalDrawable` count. Compare it with frames presented over the same interval. Record the game's physical footprint and Metal allocations separately. An object count alone cannot tell how much graphics memory remains in use. Keep heap sampling separate from clean frame timing.

Before starting an FPS chart capture, set `t.FPSChart.OpenFolderOnDump 0`. Read the saved chart files directly and verify with one short capture that no new Finder window opens before running a batch. See the [Mac memory growth investigation](../../docs/maintainers/unreal-engine-5-migration.md#mac-memory-growth).

## Optional local Mac smoke check

Use this disposable setup for an interactive diagnostic. The [migration checks](../../docs/projects/unreal-engine-5-9-upgrade-tech-design.md#33-qualify-packaged-play-for-release) require separate packaged play.

Build the Rust binary with `cargo build --release --locked --offline -p openlegend-game-server` from `native/`. Supply a matching compiled language release from the linked server entry instructions. The disposable Unreal world does not need the web tools build. Point the disposable runner at a local PostgreSQL cluster where you can create a temporary database. In the examples below substitute fresh, task-owned paths for both output directories and use the same world path in both terminals.

```sh
export OPENLEGEND_FIXTURE_ADMIN_URL=postgresql://127.0.0.1/postgres
pnpm exec tsx scripts/unreal-disposable-world.ts /private/tmp/openlegend-ue-world \
  /path/to/language
```

The command above opens the small geometry smoke world. For an ordinary Main playtest, add `--main` and set `OPENLEGEND_FIXTURE_ARTWORK_SOURCE_URL` to a local game database with a [synced asset catalog](../../docs/asset-workflow.md#shared-asset-authority). The runner copies the selected release and its access records into the temporary database and binds it before the world is ready to serve. The game package and the server must use the same asset index. The runner defaults to `assets/locks/development.json` and honors `OPEN_LEGEND_ASSET_INDEX` for another exact release.

For the [3× landscape](../../docs/worlds/base/landscape.md#regional-development-sample), use `--ridge` in place of `--main` with the same artwork source and a fresh output directory. Start at the hearth as usual. Follow the east ridge above the pass or head south along the river to the two crossings. An existing Main save keeps its own landscape. When the server’s spatial settings change, [export a matching release](../../README.md) from its current database before launching it with the new binary.

To replay the grant-bound canopy and gated-enclosure build, use `--restricted-camp` in place of `--main` with the same artwork source. Ordinary Main uses phased construction. [Camp setup and material route](../../docs/projects/editable-shelters-tech-design.md#project-resync)

For the fitted combat trial, package with `--combat-fit-plan apps/unreal/tools/combat-fit-trial.json` and use `--combat-fit-receipt /path/to/build/receipt.json` in place of `--main`. Use the same artwork source database. The runner verifies the artwork release against the receipt and pins the fitted exports from that package. To exercise Ada's fitted punch, append her actor ID `entity-0002` to the disposable world command. [Qualification status](../../docs/maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery)

The runner prints the temporary database name and keeps it available. In another terminal, use the same PostgreSQL host, port and user with the printed database name. The world ID is `ue-preview`. Start Rust with the local-only environment below.

```sh
OPEN_LEGEND_AUTH_MODE=local OPEN_LEGEND_HOST=127.0.0.1 PORT=3210 AI_BUDGET_USD=0 \
OPEN_LEGEND_DATABASE_URL="postgresql://127.0.0.1/PRINTED_DATABASE?sslmode=disable" \
OPEN_LEGEND_DATA_DIR=/private/tmp/openlegend-ue-world \
native/target/release/openlegend-game-server serve /private/tmp/openlegend-ue-world/release
```

Start with the control's Xcode 26.3, macOS SDK and Metal Toolchain. Confirm the installed engine accepts them. For the geometry world, package a Development client for `ue-preview` into a new output directory.

```sh
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
xcodebuild -version
xcodebuild -checkFirstLaunchStatus
xcrun --sdk macosx --find metal
xcrun --sdk macosx --find metallib
python3 apps/unreal/tools/package.py --engine '/Users/Shared/Epic Games/UE_5.9' \
  --output /private/tmp/openlegend-ue-mac-build --development --without-art \
  --origin http://127.0.0.1:3210 --world ue-preview
```

For full-art Main, omit `--without-art`, use a fresh output path and compare the receipt's `art.release` with the disposable world's binding. For either Development build, pass the app under `package/Mac/` to the [background driver](#background-mac-gameplay-checks).

Inspect a frame and click **Sign in**. Open the **Game menu** with Escape. If it offers **Take control**, select it. Then choose **Back to the world**. If the diagnostic world was explicitly paused, a local administrator can resume it from this menu. The cursor starts free. Click a visible subject to inspect it, click walkable ground to walk there, or right-click a subject for its actions. Hold the right button and drag to turn the camera. Choose **Lock camera angle** beside the portrait to hold the current view direction. Use middle drag to pan, the wheel to zoom and Home to recenter. Shift-right drag also pans during manual play. X cycles Follow, Elevated and Shoulder. Releasing the button or closing a menu should leave the character in place.

Pick a visible NPC or select one from **In view**, then choose the offered speech action. With character AI disabled or no player allowance, Rust shows why speech is unavailable, including unaddressed speech. To exercise sending, captions, replies and cancellation without provider charges, use the controlled local HTTPS provider and a test allowance in a disposable world. Drop one acknowledgement after Rust accepts the request and verify that the original outcome appears automatically without a second submission. Keep the app open for the loopback journey, since this development sign-in lives only in the running app. Use **Retry reply** only for a confirmed failure that offers it.

After an ordinary save, stop Rust gracefully and run the same serve command with the same directory and database. Let the app reconnect and check the accepted position and permitted speech. Then stop Rust and enter `q` in the world preparation terminal to release the disposable database.

The same journey needs a separate native Win64 build and an isolated Windows test environment. Internal Development gives early feedback. The signed release and two-device gates retain their own requirements.
