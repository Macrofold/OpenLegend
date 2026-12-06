# Open Legend Unreal player

This project contains the independently authored Unreal client covered by the accompanying MIT license. Unreal Engine and its dependencies retain their own terms. The client uses the public gameplay interface of the separately operated Rust game server.

The player uses the existing Rust world and connects through the public gameplay interface. Its camera modes share one permitted scene. The client submits intentions and recovers original outcomes. Rust retains the authoritative clock, access, movement, hearing, decisions and saves.

## Build the first slice

Use an installed or built Unreal Engine 5.8.4 with its native SDK. Use the same project on Windows x64 and Apple Silicon. Keep the inputs and approved target devices recorded under [UE01](../../docs/maintainers/unreal-engine-5-migration.md). The engine source checkout is useful for reference. An unattended cook requires the built editor, Automation Tool and engine content.

Configure the trusted world origin and world ID in the external build staging configuration. For development only, use `-OpenLegendOrigin=http://127.0.0.1:PORT -OpenLegendWorld=WORLD_ID` with the Rust server's explicit local development authentication. Hosted sign-in opens the system browser. The desktop session has its own credential.

The [unattended build recipe](tools/package.py) stages the committed client in an external directory and records the build receipt. Use it with a fresh external destination. For builds with artwork, run `python3 -m pip install "fonttools[woff]"` to unpack the released Gelasio and Figtree menu fonts. The recipe draws the bundled world's cold and lit campfire once using headless Chrome or Playwright Chromium (`pnpm exec playwright install chromium`). The packaged game reads the resulting textures.

Before running the packaging command, follow the [build reuse rule](../../.agents/rules/verification.md#reuse-the-working-build-and-setup).

```sh
python3 apps/unreal/tools/package.py --engine /path/to/UnrealEngine \
  --output /path/to/new/build-directory \
  --origin https://world.example.org --world my-world
```

Use the Mac app or Windows executable listed in `receipt.json`. Start verification with `-windowed` every time. The packaged executable also requests windowed mode before Unreal reads saved display settings. Run the [existing Rust server](../../README.md#run-the-stand-alone-rust-server) separately for the selected world. Use WASD to walk and X to switch cameras. Lock camera angle holds the direction you chose while the character turns and walks. Left-click a target to inspect it or open ground to walk there. Briefly right-click a target for its actions. Hold the right mouse button and drag to look around. Drag right to look right and up to look up. Use the bottom bar, C or I for Character and Inventory. J opens Journal, M opens Map and K opens Crafting. Shift+S opens Speak, Shift+A opens Act, and Shift+T toggles combat mode. The reader also links to Notes and Events. The campfire opens the **Game menu** for nearby people and objects, actions, camera controls and sign-out. Administrators can pause or resume the world there. The world keeps running while the window is unfocused or disconnected. Escape closes the current window or opens the Game menu from the world. The [migration tracker](../../docs/maintainers/unreal-engine-5-migration.md) lists retained gameplay work and later platform qualification.

On Mac, the packaged player uses the display’s native backing scale. At 2×, launch with `-windowed -ResX=2560 -ResY=1600` for a 1280 × 800 logical viewport. For a 1× comparison, use `-windowed -nohighdpi -ResX=1280 -ResY=800`.

The package recipe imports the selected people, animals, tools, resources, camp objects, movement clips, woodland scenery and parchment map from the exact development artwork release. The player interface uses the released campfire seal, button artwork, silver and gold icons, fonts, item and character portraits, and 19 selectable character frames. Choose a frame in **Character** and the same choice appears while walking. Unreal places the scenery at the public positions sent by Rust and shades the ground with the colors on the installed map. Mike uses his existing full-body illustration as a temporary camera-facing stand-in. Ada and Mara use their selected character-sheet models. Tavin Vale, Kest and Orin use their existing released game models. The package includes the notices, and the build receipt records the artwork identities. Rust must publish the matching permitted release and appearance. Other appearances use the existing geometry fallback. Use `--without-art` for a local geometry diagnostic.

The player retains exact outstanding requests in the OS credential vault. Each recovery scope has an ordinary command or chat slot and separate slots for stopping work and ending an offer. A delayed chat reply leaves both controls usable. The [receipt bound](../../docs/limits/interface.md#unreal-client-qualification) covers each original request plus metadata. On return, the same account can check its original results under current access.

Unreal follows the acknowledged reply ID in the signed recent jobs. **Check result** uses the original receipt if a reply leaves that list or its acknowledgement was lost. **Retry reply** is available for a confirmed failure while the player controls the original speaker and has **Manage access**.

## Local Mac launcher

Use [the standalone launcher](tools/play-local-mac.sh) with the packaged Mac app, trusted release directory, Rust server executable and world ID. Set `OPEN_LEGEND_DATABASE_URL`, `OPEN_LEGEND_DATA_DIR` and `PORT` for that local world. To offer **Restart scenario** in the Escape menu, set `OPEN_LEGEND_CREATION_OPENING_SHA256` to the reviewed release's published opening digest. Restart asks for confirmation, then opens the selected start running and keeps the prior world under **Before last load** in Checkpoints.

The packaged game starts in a regular window. Debug and Development games show Unreal’s FPS and frame-time counter when the local player starts.

The Mac launcher fits the window to the main display using backing pixels. It defaults to 1920 × 1080. To save a size for one monitor, run `defaults write org.openlegend.launcher WindowSizesByDisplay -dict-add "$display_uuid" 3840x2160` with that display’s Core Graphics UUID. An explicit `OPEN_LEGEND_WINDOW_SIZE=960x680` overrides the saved size for one launch. See the [Unreal playtest launch rules](../../.agents/rules/verification.md#windowed-unreal-playtests).

The launcher loads `.env` for the configured AI services and defaults to $10 for the current game launch. Closing the app drains the dedicated server and ends that allowance. Switching windows or restarting the scenario keeps the same balance. [Local AI setup](../../docs/live-ai-setup.md)

## Optional local Mac smoke check

Use this disposable setup when an interactive diagnostic is useful. The code delivery does not require a hand-tested playthrough.

Build the Rust binary with `cargo build --release --locked --offline -p openlegend-game-server` from `native/`. From the repository root use `pnpm exec vite build --config apps/client/vite.config.ts` to supply `dist/client`. Supply a matching compiled language release from the linked server entry instructions. Point the disposable runner at a local PostgreSQL cluster where you can create a temporary database.

```sh
export OPENLEGEND_FIXTURE_ADMIN_URL=postgresql://127.0.0.1/postgres
pnpm exec tsx scripts/unreal-disposable-world.ts /private/tmp/openlegend-ue-world \
  /path/to/language dist/client
```

The command above opens the small geometry smoke world. For an ordinary Main playtest, add `--main` and set `OPENLEGEND_FIXTURE_ARTWORK_SOURCE_URL` to a local game database with a [synced asset catalog](../../docs/asset-workflow.md#shared-asset-authority). The runner copies the selected release and its access records into the temporary database and binds it before the world is ready to serve. The game package and the server must use the same asset index. The runner defaults to `assets/locks/development.json` and honors `OPEN_LEGEND_ASSET_INDEX` for another exact release.

To replay the grant-bound canopy and gated-enclosure build, use `--restricted-camp` in place of `--main` with the same artwork source. Ordinary Main uses phased construction. [Camp setup and material route](../../docs/projects/editable-shelters-tech-design.md#project-resync)

For the fitted combat trial, package with `--combat-fit-plan apps/unreal/tools/combat-fit-trial.json` and use `--combat-fit-receipt /path/to/build/receipt.json` in place of `--main`. Use the same artwork source database. The runner verifies the artwork release against the receipt and pins the fitted exports from that package. To exercise Ada's fitted punch, append her actor ID `entity-0002` to the disposable world command. [Qualification status](../../docs/maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery)

The runner prints the temporary database name and keeps it available. In another terminal, use the same PostgreSQL host, port and user with the printed database name. The world ID is `ue-preview`. Start Rust with the local-only environment below.

```sh
OPEN_LEGEND_AUTH_MODE=local OPEN_LEGEND_HOST=127.0.0.1 PORT=3210 AI_BUDGET_USD=0 \
OPEN_LEGEND_DATABASE_URL="postgresql://127.0.0.1/PRINTED_DATABASE?sslmode=disable" \
OPEN_LEGEND_DATA_DIR=/private/tmp/openlegend-ue-world \
native/target/release/openlegend-game-server serve /private/tmp/openlegend-ue-world/release
```

Use Xcode 26.3 with its macOS SDK and Metal Toolchain. Check the tools, then package a Development client for world `ue-preview` into a new output directory.

```sh
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
xcodebuild -version
xcodebuild -checkFirstLaunchStatus
xcrun --sdk macosx --find metal
xcrun --sdk macosx --find metallib
python3 apps/unreal/tools/package.py --engine '/Users/Shared/Epic Games/UE_5.8' \
  --output /private/tmp/openlegend-ue-mac-build --development \
  --origin http://127.0.0.1:3210 --world ue-preview
```

Open the native app recorded in `receipt.json` and select **Sign in**. Open the **Game menu** with Escape. If it offers **Take control**, select it. Then choose **Back to the world**. If the diagnostic world was explicitly paused, a local administrator can resume it from this menu. The cursor starts free. Click a visible subject to inspect it, click walkable ground to walk there, or right-click a subject for its actions. Hold the right button and drag to turn the camera. Choose **Lock camera angle** beside the portrait to hold the current view direction. Shift-right drag or middle drag pans, the wheel zooms, and Home recenters. X cycles Follow, Elevated and Shoulder. Releasing the button or closing a menu should leave the character in place.

Pick a visible NPC or select one from **In view**, then choose the offered speech action. With character AI disabled or no player allowance, Rust shows why speech is unavailable, including unaddressed speech. To exercise sending, captions, replies and cancellation without provider charges, use the controlled local HTTPS provider and a test allowance in a disposable world. Drop one acknowledgement after Rust accepts the request, then use **Check result** to look up the original. Keep the app open for the loopback journey, since this development sign-in lives only in the running app. Use **Retry reply** only for a confirmed failure that offers it.

After an ordinary save, stop Rust gracefully and run the same serve command with the same directory and database. Let the app reconnect and check the accepted position and permitted speech. Then stop Rust and enter `q` in the world preparation terminal to release the disposable database.

Run a separate native Win64 build and the same journey on the Windows target. Internal Development gives early feedback. The signed release and two-device gates retain their own requirements.
