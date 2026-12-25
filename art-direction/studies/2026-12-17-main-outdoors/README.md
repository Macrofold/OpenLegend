# Main on foot in Unreal Engine 5.9

For the larger opening, see [South Ridge, its field references and the route beyond Main](south-ridge.md).

## Brief and plan

On December 17 the owner selected a [grounded, cinematic live landscape](../../decisions.md#current-visual-requirements) and requested integration in the ordinary game. Use the full environment workflow with released sources and original geometry and shaders. [Eleven photographs and two comparison frames](references.md) guide observation only. No generator uploads or purchases. Owner review of the moving result remains separate.

1. Build the unchanged 96ad48176 Development package with stock 5.9.0. Use the ordinary [Main opening](../../../docs/worlds/base/first-playable-layout.md), an isolated local database, no AI spending and a fresh 1920 × 1080 offscreen profile. Save the view from the clearing and a short walk.
2. Keep the deck above the northeast outcrop as a landmark. Leave a gap from the cold fire ring toward the ford. Frame the road with broken groups of taller trees, then open the view across the rises. Work from the public terrain and scenery through Entry, the scene actor and the selected art importer. Preserve the actual solids, heights, access and resources. Check the whole supported area, including the southern reach and eastern approach to the Watchpost.
3. Compare the same opening, cameras, settings and route in the full-art package. Use the existing display lock for matched dawn, midday, late afternoon, dusk and midnight. Check live sunset and midnight separately. Inspect stepping into shallows, refusing deep water, returning over the slopes, clear construction sites and rejoining after saving. Keep captures private. Compare frame delivery only on a supported display path. Review failures, correct and repeat affected checks.

## Source manifest

| In the game | Source and rights | Preparation |
| --- | --- | --- |
| Ford and lookout trees, ground cover, stones | Poly Haven [Tree Small 02](https://polyhaven.com/a/tree_small_02), [Grass Medium 01](https://polyhaven.com/a/grass_medium_01), [Fern 02](https://polyhaven.com/a/fern_02), [Boulder 01](https://polyhaven.com/a/boulder_01), all [CC0](https://polyhaven.com/license) | The quiet GLBs in the [development release](../../../assets/locks/development.json) supply the four new meshes. [Preparation](../../../apps/unreal/tools/prepare_scenery.py) places their lowest point at ground level, corrects normals for scaling, bakes the branch atlas UV transform and adds a height channel for wind. The authored width and height are metres. |
| Woodland and shrubs | Existing canopy release, including [Quaternius vegetation](https://quaternius.com/packs/stylizednaturemegakit.html) and [Poly Haven fir](https://polyhaven.com/a/fir_sapling_medium), CC0 | Retain the existing foliage material, public wood traces and instanced batches. The package includes source catalogs under `OpenLegend-Art-Notices`. |
| Forest floor, damp margins and layered limestone | Rob Tuytel, [Forest Ground 01](https://polyhaven.com/a/forrest_ground_01) and [Mossy Rock](https://polyhaven.com/a/mossy_rock), [CC0](https://polyhaven.com/license) | The [first six locked JPEGs](../../../assets/locks/outdoor-materials.json) include diffuse, DirectX normal, and ambient occlusion, roughness and metallic channels packed in RGB. Use two metres and three metres per tile respectively. The surfaces are dielectric. |
| Paths, banks, stream, rock faces, weathered deck and timber | Project-authored [surface code](../../../apps/unreal/tools/OutdoorSurface.ush), [detail bake](../../../apps/unreal/tools/render_world_art.cjs) and [outcrop mesh](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendOutcrop.cpp), [channel geometry](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendRiver.cpp) and [water shader](../../../apps/unreal/tools/RiverSurface.ush) under the [Unreal client terms](../../../LICENSING.md#unreal-desktop-client) | Preserve the approved starting supports. The longest contiguous outcrop gets deeper joints and more debris. Its four cells are at the lookout. Existing structures keep their sizes, openings and intended uses. |

[Quixel scans](https://www.fab.com/sellers/Quixel%20Megascans?q=primeval), [European Black Alder](https://www.fab.com/listings/9de7ce19-5813-42d2-a5f0-5e6447006f72), the [village kit](https://www.fab.com/listings/2e11a225-a6ea-4781-a3e1-fe975b461894) and [Electric Dreams](https://dev.epicgames.com/documentation/unreal-engine/electric-dreams-environment-in-unreal-engine) contributed no payloads. The already released boulder and original fractured slabs cover the roles of the optional [moss rock set](https://polyhaven.com/a/rock_moss_set_01). The atmosphere uses [Unreal components](https://dev.epicgames.com/documentation/en-us/unreal-engine/environmental-light-with-fog-clouds-sky-and-atmosphere-in-unreal-engine) on the existing scene actor. Nothing was purchased or sent to an image generator.

### Reproduce the cook

The command below uses public art. The [eight-tree comparison](#recreate-the-local-tree-inputs) and the [36-model meadow and cliff comparisons](#restoring-the-private-inputs) each require their own private inputs and matching code revision.

With the pinned dependencies installed, use a fresh output path outside Git. The packager creates the build directory and reads a committed project. Match the [Mac driver and ordinary Main setup](../../../apps/unreal/README.md#optional-local-mac-smoke-check) to the local server world ID `ue-preview`. Pass `--main` to the server runner for the normal 128 × 112 m opening.

```sh
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
python3 apps/unreal/tools/package.py --engine '/Users/Shared/Epic Games/UE_5.9' \
  --output "$HOME/OpenLegend-main-build-$(uuidgen)" --development \
  --origin http://127.0.0.1:3237 --world ue-preview
```

To reproduce the Development cook from the source files, add `--outdoor-source "$workspace"`. In that directory, create `apps/unreal/Content/Outdoor/`. Download the three unmodified 2K JPEGs from each of the two Poly Haven file lists for [Forest Ground 01](https://api.polyhaven.com/files/forrest_ground_01) and [Mossy Rock](https://api.polyhaven.com/files/mossy_rock). Use the keys `Diffuse`, `nor_dx`, `arm`, then `2k`, `jpg`, `url`. Add the eleven maps in [Woodland sources](#woodland-sources) and the combined fir PNG in [Ford materials and reproduction](#ford-materials-and-reproduction) for the current build. Preserve the filenames. The packager verifies the staged copies against the index. Keep that workspace and all generated Content outside Git. No game clock override or replacement map is needed.

## What drives the scene

The packaged client starts on `/Engine/Maps/Entry`. The [ordinary opening](../../../packages/domain/src/worlds/base/world.ts) prepares Main with seed 73. Rust saves and supplies its public layout. The [landscape pass](../../../packages/domain/src/worlds/base/landscape.ts) runs once when making the opening. It leaves the smaller diagnostic world alone. There is no additional level to open.

The player arrives at (11, 13) at 08:00. The ford runs west through the four wading cells at x 1–2, z 11–12. The north and south sides of the channel remain impassable. The deck above the four joined rock cells is northeast of the fire. The Watchpost's front opening is at (103.25, 22.5). The farther woodland and the broad bend of the river are south of the old 62 × 54 m starting area.

The first outdoor delivery had 3,659 scenic placements. It uses 536 trees, 96 shrubs, 286 ferns, 378 boulders and 2,363 grass clumps. Each clump combines the scan with 88 short, curved blades that share its wind. These counts exclude the client’s decoration on the shoreline and distant ground. The [hills](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendHorizon.cpp) outside the supported terrain follow the mouths of the river at the edges. The client keeps a gap for the shoulder camera at the ford and omits decoration around committed structures. Retained woodland trunks still participate in camera and pointer queries. New decorative plants and boulders provide no such triangles. The camera hides its own illustrated body when a close obstruction brings it within 1.1 m of that body's centre.

The water follows each original support, 5 cm above its surface. The revised client places it over a separate visible bed and requests reflections through Unreal's Single Layer Water pass. The sun, shadowless moon, sky fill, height fog and wet highlights read the same displayed hour. Exposure stays fixed and the sky cube stays neutral before tinting. The first delivery used no dynamic bounce, cloud layer, volumetric shaft or Nanite pass. See [renderer choices](../../../apps/unreal/README.md#main-outdoor-art).

## Publication and package inputs

The owner cleared the two sets of CC0 scans for public development delivery. The `development-outdoor-materials` selection at revision 1 references the exact [outdoor material lock](../../../assets/locks/outdoor-materials.json). Public verification read all 22,268,395 bytes across six files. The final import used that public selection alongside 354 files from the existing development release. No vendor pack, game frame or playtest image was published.

## First packaged pass

December 17, 2026. The unchanged baseline and the first dressed client both ran as packaged Mac games. The first ford approach exposed a trunk that pushed the camera into the portrait. The first pass also left an abrupt horizon and isolated dark grass stems. The revised approach keeps the landing clear and adds hills and broader clusters. A conservative crown check found one tree reaching into the south meadow reservation. The revised placement check found no overlap with any of the three plots and no starting body overlapping the new bank or shrub groups. The serialized opening was unchanged outside scenery in that last adjustment.

### Mac gameplay evidence

The control used `96ad48176`. The Mac client used `90b604f9d`. The full walk used the opening from `736dbf5b2`. The delivered opening and last ford check used `c6198f361`. The subsequent formatting pass preserved the parsed art recipe. The Development package ran on macOS 15.7.3, M1 Pro, 32 GB, stock UE 5.9.0 CL 61469031, Xcode 26.3. All 65 installed output files matched the package receipt. The Editor target, asset importer and cook ran unattended. Import reported 19 warnings including transient skeletal body scales, asset renames and the Metal shader model fallback. The final cook reported zero errors and zero warnings. Interactive editor startup was not qualified. Deep signature verification of the installed editor failed at the nested Steam library. The game app passed strict signature verification.

The [background driver](../../../apps/unreal/tools/playtest-mac.py) uses an isolated, signed copy and routes input through Slate. The ordinary welcome screen and local sign-in led to the Wayside hearth. The server used local authentication, PostgreSQL and zero AI spending. One preliminary run stopped at the residents near the ford and the driver then rejected a key name. The completed loop started fresh. The five views use the same shoulder position and heading. The control shows 06:40, 12:40, 16:40, 18:40 and 00:40. The full loop reads one game minute earlier and the delivered opening one minute later. The display lock leaves the world running, so people and wildlife can move.

The character crossed the wading strip both ways, reached the reeds, passed the road and ramp, entered and exited the Watchpost, followed the east boundary to the southeast corner and went west across the southern woodland. Existing outcrops stopped movement and required a detour. Steering into the wider river bend kept the character at the bank. From there the player went northeast to South meadow plateau. The hearth placement preview reported the occupying deer, then required materials at the same spot once the deer had moved. The preview was cancelled. No structure was committed or fire lit. The walk continued past East clearing and Western supplies approach to the hearth. The map also showed the discovered meadow marker on return.

The player returned to the water at sunset, then walked up the ramp to the supply chest. A live 17:22–18:22 sequence at the bank retained 202 consecutive frames. Another 114 frames on the deck crossed from 23:48 on day one to 00:21 on day two. The display lock was off. No abrupt light change was visible. The largest change in mean display brightness between adjacent samples in three fixed rectangles per clip was 1.202 and 0.109 respectively on a 0–255 scale. These were small regions of sky, bank and water at sunset and sky, ground and timber at midnight. After stopping the client and server, Rust reopened revision 943. Sign-in restored the deck position, discovered markers and supply chest.

The low west bank still looked empty on the approach. The last opening adds two asymmetric stone groups and clumps of low plants. Comparing both serialized openings found only 514 additional scenery entries and the associated digest changes. All additions stay on the decorative strip outside the west boundary, with at least 4.7 m of room behind the landing. The same package ran through sign-in, five lighting views and the ford again. The player reached the west limit, returned east to the hearth and inspected the crossing in low sun and at night. A second full restart reopened revision 184 beside the ford. The position and rock groups persisted and the player walked back into the water. The long woodland loop and live time sequences were not repeated for this change.

### Original private local delivery

On the build Mac, keep `~/Documents/ChatGPT/OpenLegend-art/2026-12-17-main-outdoors/` together. With PostgreSQL running on port 5432 and port 3237 free, double-click `Play Main.command`, leave Terminal open and select **Sign in**. This starts the loopback server and opens the packaged client in a window. It uses a fresh dedicated local save and a zero AI budget. Closing the app stops that server. The launch script passed shell syntax checks and the dedicated opening passed the server's `check-open` at sequence zero. Window activation was not exercised. The packaged gameplay checks used the isolated background driver.

Open `study/review/Compare.html` for the slider, clips and route. `Field board.html` uses remote thumbnails. The `before` and `shore` folders supply the slider. The `final` folder records the earlier full loop, including a continuous 25.6-second walking excerpt and the two clock clips. The MP4 files preserve the intervals between captures with held frames and no sound. The capture index records the hashes and write times of 678 original frames. The local readme identifies their separate archive on the external drive. The local package, database and private review files are separate from the Git checkout and public texture store.

### Reading timings

The Mac profile used Metal SM5, FXAA and fixed exposure. The driver requested 1920 × 1080 at 100% and a 15 fps limit. The first five rows sample Unreal's on-screen frame counter. The last two rows use the write times of consecutive PNGs. Full-frame readback, compression, machine load and different people at the crossing distort the results. Matched inputs covered different distances between frames. The private image `Frame times.png` shows the counter samples with the runs in column order from top to bottom.

| Measure in ms | Original | Full loop | Economy | Delivered |
| --- | ---: | ---: | ---: | ---: |
| Noon at the clearing | 66.67 | 68.13 | 59.75 | 66.71 |
| Looking toward the deck | 66.72 | 70.99 | 16.48 | 71.77 |
| Looking west before the crossing | 66.70 | 66.69 | 50.86 | 75.12 |
| During recording, frame 12 of 0–26 | 199.56 | 235.26 | 233.19 | 230.41 |
| During recording, frame 26 | 263.60 | 304.01 | 273.74 | 311.08 |
| Median interval between 27 captures | 255 | 327 | 309 | 305 |
| 95th percentile interval between captures | 321 | 362 | 381 | 416 |

The Economy comparison used the same opening as the full loop and a 12:34 display lock. Changing **Camera & graphics** from Detailed to Economy switched shadow quality from 3 to 1 in the log. Ground shadows largely disappeared. Frame counter readings below the requested 66.67 ms interval mean the cap cannot be assumed to hold after applying settings. The median capture interval improved but the 95th percentile worsened. Keep Detailed as the default. This evidence cannot isolate GPU savings.

Both builds logged four failed Metal compute pipeline creations. Each requested 49,152 bytes of threadgroup memory on a device with a 32,768-byte limit. The game continued. Separately, [windowed Mac memory growth](../../../apps/unreal/README.md#mac-profiling) remains open on the stock engine. The captures do not establish normal display performance, the effect of those errors, release stability or Windows parity. Windows and interactive device measurements remain open.

The first landscape pass fell short of the requested realism. Grid edges remained visible in the opaque water and short stone walls. Some slopes look bare, crowns repeat, close branches crowd the camera in the east and the illustrated player and dark placeholder bodies draw the eye. The unlit ford is visible at midnight but has little contrast. The crossing and the open approaches are the priorities for further work. See [the current art tracker](../../../docs/maintainers/art-direction.md#ad09--landscape-and-asset-comparisons).

[Build and play](../../../apps/unreal/README.md) · [Landscape acceptance](../../../docs/features/unreal-player/landscapes-and-building.md) · [AD09](../../../docs/maintainers/art-direction.md#ad09--landscape-and-asset-comparisons)

## Second pass on the river and woodland

The first playtest left straight water edges, squared stone, repeated crowns and exposed slopes. On December 17 the owner asked for those failures to be corrected and for a new walk. Use the same engine and artwork release, the approved [field references](references.md) and the [flow and bank study](../../../research/aaa-cinematic-art/04-world-environments.md#water-erosion-cues-and-shore-transitions). Preserve every original support, resource, interaction and crossing decision.

1. Follow the real liquid and wading masks with a visible bed and a separate [Single Layer Water](https://dev.epicgames.com/documentation/en-us/unreal-engine/single-layer-water-shading-model-in-unreal-engine) surface. Use wet stone, changing depth, riffles, reflections and a moving highlight. Keep the current hour, pause and reduced motion controls.
2. Break up stone profiles and tree silhouettes and follow the terrain with clustered vegetation and distant tree lines. Preserve the existing wood used by camera and cursor queries. Keep the original sight lines to the ramp and the ford.
3. Package Mac Development again. Check both banks, the five hour views, Watchpost, outer woods, river bend, plateau, return to the clearing and deck. Compare the same locations with the previous pass and the specific features in the photographs. Keep the footage private and separate from the first delivery.

### Geometry and appearance

The previous Mac opening contained 2,324 placements. The first water build had 3,277 placements. Rechecking clearance for taller grass removed 45 clumps. A further 427 pieces of fallen stone and grass tuck against the existing rock faces. The resulting 3,659 placements retain all 514 trees with wood used in camera and pointer tests. The prepared maps agree exactly on terrain definitions, tiles, levels, surfaces and blockers. More grass and ferns cover the rises. Branch sprays interrupt the crown outlines. The rock builder keeps the supported rim close to its query bounds and cuts deeper clefts beneath it. The client seats the distant tree groups and stone on the actual hill triangles.

The [river](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendRiver.cpp) uses continuous banks between the public tile centres. A distance field drives both the raised wet strand and the submerged gravel. The second texture coordinate carries the local current through the ford. Flow slows against the edges, breaks into shorter waves over the shallow bar and deflects around the partly submerged slabs. The same centres that place those slabs control the downstream flecks. Foot movement through a wading cell sends a short radial disturbance. This is a visual response with no new physical forces or water simulation.

A local diagnostic evaluated the field using the prepared Main tiles and a standalone copy of the field math. All 127,588 in-bounds samples at cell centres and quarter-metre offsets agreed with the wet and dry classifications. This includes the west landing, the tip of the shallow pool and the bend near (8.25, 45.75) where the first contour calculation crossed the boundary. Restricting the fine grid to strips near the channel reduced the bank and bed mesh from 197,280 to 119,408 triangles before the separate water sheet. These are geometry counts, independent of frame timings.

### What changed after the first crossing

The first water package (`d52bea2e7`) ran through sign-in, the clearing, the west landing, back to the track and up to the rise. It showed tree reflections. The uniform pale stones, weak ripples, white trunks and the projecting caps on the lone outcrops were conspicuous. Keep the evidence in `first-water/`. This intermediate package is superseded.

The next build (`56d980d98`) connects the original bark atlases, tapers the undercuts over a longer section of each face and breaks up their bases. Its wet edge uses the selected stone and leaf litter alongside finer, less regular gravel. The broader waves lose contrast as they become smaller than a pixel. They use the existing visual motion controls. The [Crimson Desert fishing frame and the Wharfe photographs](references.md) informed the change from bright open water to dark reflections. The [water research](../../../research/unity-unreal-runtime/13-environment-water-and-material-interaction.md) guided the separation between surface response and movement rules.

### Second packaged walk

The `loop` folder covers the package built at `56d980d98`. On the same Mac at 1920 × 1080 with Detailed shadows and the 15 fps limit, the clearing, deck approach and west view showed 66.71, 71.34 and 72.31 ms. Ford frame 12 showed 238.96 ms with screen capture active. The 27-frame crossing lasted 8.33 seconds, with 298.64 ms between captures at the median and 345.50 ms at the 95th percentile. Capturing a full frame waits for the renderer. These intervals include that cost.

The walk crossed to the west landing, stopped against the blocked northern edge, crossed back, went past the ramp and entered the Watchpost from the north. It continued to the southeast edge, west through the woods and up to the wide bend. The map marker stayed fixed when walking into deep water. The player turned inland to reach South meadow. The building preview showed the footprint. The character lacked materials for a hearth. No construction was committed.

The character went down near East clearing. Giving up that life and returning near the hearth was the normal in-game recovery in this disposable world. The walk retraced the approach from the other side, crossed the Western supplies approach and returned to the river. The character climbed the ramp and pointed at the supply crate in the dark. After the client and server stopped, `check-open` read revision 935 at sequence 30,747.

With the display lock released, 126 frames covered 17:40–18:19 at the river and 125 covered 23:43–00:22 at the crate. The largest adjacent changes in mean display brightness across sampled sky, water and grass rectangles at dusk were 0.59, 2.55 and 0.63 on a 0–255 scale. The sky, crate and deck rectangles changed by at most 0.16 across the midnight recording. The two JSON files alongside the clips give the areas and per-frame results. These observations apply to that camera and scene.

At the bend, equal wave spacing stood out against the tree reflections. At the eastern edge, a strip of undressed soil and close leaves entered the view. The next revision bends the wave trains with two moving noise fields, carries the same forest floor beyond the boundary, adds groups of low plants on the far shore and masks leaf cards very close to the camera.


### Delivered river build and play record

The new local delivery is `~/Documents/ChatGPT/OpenLegend-art/2026-12-17-main-river/`. On the build Mac, leave port 3237 free, run PostgreSQL on port 5432 and open `Play Main.command`. Keep Terminal open and select **Sign in**. Press **X** once for the close shoulder camera and hold the right mouse button while dragging to look west. Walk toward the gap between the reeds. Closing the game stops its local server. The launcher uses a separate Main save and disables paid AI. The earlier delivery stays alongside it for comparison.

The Mac Development package, receipt and signed app match source `c75e14ef4`. Unreal 5.9.0 cooked Entry with zero errors and zero warnings. The import reported zero errors and 20 warnings covering asset renames, temporary skeletal body scales, Metal switching to SM5 and tracing becoming unavailable in that process. All 65 receipt files matched their sizes and SHA-256 hashes. The background driver ran the packaged game with the same local server and world release. The desktop launcher passed a shell syntax check. Its own database still opened at sequence zero after playtesting. The interactive editor signature issue, windowed memory issue, four Metal kernel failures and absence of Windows measurements described above still apply. No new asset release was necessary.

Open `study/review/Compare.html` for nine comparisons, eight clips and the link to the field board. The ford and arrival views reuse the same inputs, with a minute of difference in the displayed hour. At the wide bend the two viewpoints differ slightly. The route log identifies the build for each recording. The viewer loaded all nine pairs, the supporting images and video metadata. The capture index includes 608 original PNG frames verified against the separate archive named in the local readme. Recordings keep the elapsed time between captured frames. The approved background capture path is slow and silent.

| Packaged Mac observation, milliseconds | Previous outdoor build | Delivered river build |
| --- | ---: | ---: |
| Noon in the clearing | 66.71 | 66.77 |
| Facing the deck | 71.77 | 71.99 |
| West toward the ford | 75.12 | 73.33 |
| During recording, frame 12 | 230.41 | 216.99 |
| Median interval between captures | 305 | 293.88 |
| 95th percentile interval between captures | 416 | 341.16 |

These use the same settings as the earlier timings. The 27 frames of the new approach span 7.84 seconds. The on-screen readings and capture intervals cannot establish a speedup. The display lock held minute 40 at the five comparison hours at both the hearth and the river. The continuous sunset and midnight recordings are from the preceding build. They cover the same clock and lighting code.

The delivered client reopened the previous walk on the deck. On a separate fresh copy it entered at the hearth, crossed Main NW to the west bank and returned. A PostgreSQL statement timed out during a save near the ramp. The world paused and the server reported a failed write on shutdown. The next sign-in recovered the last committed position about 1.5 m back, at sequence 6,173. Low free space on the Mac prompted a second stop at sequence 8,936. These interruptions are in the route record. The local database error is unresolved. The affected run cannot establish uninterrupted save reliability.

After restarting, the player walked east through the Watchpost entrance, followed the eastern boundary to the southeast woods and skirted a stone pillar on the return west. Pressing forward at the deep bend left the map marker at (642, 706). The player walked inland to South meadow. The build preview rejected ground occupied by an animal and identified missing materials on clear ground. No structure was placed. The player returned through East clearing and Western supplies to the hearth, climbed the ramp and highlighted the lookout crate. After shutdown the server read revision 632, sequence 24,464. A fresh sign-in placed the character on the deck at the same map marker (699, 219).

### Comparison against the field board

The [Wharfe views and Crimson Desert fishing frame](references.md) separate the dark reflection of trees from bright shallows. The bend now shows that separation and a less regular pattern of moving highlights. The ford shows gravel and a break in the grass in both directions. The bank in the close downward view still has an angular lip. The wider reach lacks the long, interlocking shelves of stone and grass in the references. Reflections depend on the visible scene.

The Gordale photographs show long seams crossing several faces at different heights. Scree and shadow now break up the base of the lookout, but isolated climbable rocks still read as pillars. The woodland floor continues past the eastern border. Trunk shapes still repeat, nearby leaves can show their triangles and sections of the outer hills are thinly covered. The buildings lack the roof, garden and tree layers in the Pax Dei frame. The illustrated player, fallback bodies and weak contrast in deep shade at night remain conspicuous. [AD09](../../../docs/maintainers/art-direction.md#ad09--landscape-and-asset-comparisons) remains open.

## Woodland, meadow and lighting pass

The owner requested a stronger canopy, crags and meadows at full resolution after reviewing the river build. Keep its crossing, movement, lighting clock and ordinary start. Use the same field board and the delivered river package as the comparison.

1. Inspect the real quality settings. Replace small texture inputs with cleared high resolution sources and rebuild the crowns, stone joints, grass and distant stands. Preserve the exact query wood, supported surfaces and original clearances.
2. Use dynamic sunlight and contact shadows, full resolution reflections on water, ambient occlusion and native resolution antialiasing. Compare the shoulder camera while stationary and moving, including the character cutouts and water.
3. Cook the current Mac game. Recheck both sides of the ford, Watchpost, outer woods, southern bend, meadow, return and deck. Retain matching 1080p frames and check the highest practical native-resolution view separately. Keep evidence private.

### Woodland sources

For the woodland build, the public development [material index](../../../assets/locks/outdoor-materials.json) selected `sha256-20983916f59fa54c4cea016c72d5017e5ffa6fe05bda1d5cb95d0f89b6c01bdc`. Its 17 original Poly Haven [CC0](https://polyhaven.com/license) JPEGs total 63,515,504 bytes. This keeps the earlier ground and stone maps and adds the following eleven images. Publication and a full readback used the development store. No commercial packs or reference photographs enter this build.

- [Jolcham Oak Bark 01](https://polyhaven.com/a/jolcham_oak_bark_01) and [Leafy Grass](https://polyhaven.com/a/leafy_grass) supply diffuse colour and DirectX normals. Follow the file-list recipe above for `jolcham_oak_bark_01` and `leafy_grass`, omitting `arm`.
- [Tree Small 02](https://polyhaven.com/a/tree_small_02) supplies trunk, branch and leaf colour. [Grass Medium 01](https://polyhaven.com/a/grass_medium_01), [Shrub 04](https://polyhaven.com/a/shrub_04), [Fern 02](https://polyhaven.com/a/fern_02) and [Boulder 01](https://polyhaven.com/a/boulder_01) supply one colour atlas each. For each asset slug use `https://api.polyhaven.com/files/<slug>`, follow `gltf → 2k → gltf → include` and take only the named JPEGs in the [recipe](../../../packages/domain/src/worlds/base/outdoor-art.json). The existing development art release supplies the corresponding mesh files.

[Preparation](../../../apps/unreal/tools/prepare_scenery.py) preserves the three query trees' wood geometry and builds different branch patterns from [editable masks](../../../apps/unreal/tools/crown.py). The bark scan wraps in world space. Leaf tips move more than roots. On the terrain, a second grass layer stays within each approved patch. Its short blades receive shade. Fresh Main asks the taller parent clumps to cast shadows at 40 cm and above. Saved worlds keep their authored placement flags and receive the new material and silhouette work.

The [ridges](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendHorizon.cpp) use separate shoulders and open gullies. Exposed beds suppress trees and favour loose stone. The horizon reserves 395 trees for the west and northwest, 330 for the other near stands and 210 for distant slopes. The cliff feet can carry 120 stones. A separate thicket fills part of the 13 m border, starting 6.5 m from playable ground. It skips the river outlets. All these background components have collision, navigation and pointer queries disabled. Within the map the original solid rocks still provide exact support. The walls in this trial shared tilted layers and fracture lines. See [South Ridge](south-ridge.md#survey-patch) for the current fit. Review caught a 24 cm mismatch at some top edges. The shoulder treatment here reduced recession to under 4.4 cm on exposed faces and 6.8 cm per axis at corners, with up to 3.5 cm of vertical wear on the outer edge.

### Changes after walking the first woodland package

In the first package (`f19f8c4d3`), the clearing read as bright turf dotted with dark plant islands. The bank tree looked sparse, particularly when repeated uphill, and the limestone still had a vertical box outline. These are the shoulder views in `first/`, including a stop on the far bank at x = 0 m, z ≈ 11.2 m.

- The terrain now carries more leaf and normal detail in the open and more distinct patches of litter in shade. Tips on the grass and tree crowns transmit more light. Thin foliage textures preserve coverage as their mip levels change. The bank tree has 513 additional masked branch sprays within the original canopy. A comparison of the prepared meshes found the three interactive trunk position and index buffers identical to the source.
- Mixed tree stands follow the ridges. A placement probe on Main counted 395 trees in the western stand, up from 103, with 202 above the 10 m contour. The new rock spurs stay within the original blockers. A geometry probe checked 114,688 spur configurations for limits and degenerate triangles. These are placement and geometry observations only.
- The intermediate `54b516d3f` packaging run was cancelled at review. The river renderer supplies the ground behind the west bank as well as the water. The separate fringe pass had skipped those surfaces. The next revision plants the dry outside part of that strip without drawing the ground twice. It preserves the riverbed and movement data.
- The previous river pass already ran at 100% screen percentage. Its FXAA and lighter shadow settings are replaced by native-resolution temporal antialiasing, a 4096-pixel near shadow limit on Detailed, contact shadows and stronger shafts at low sun. The camera uses fixed exposure. The river requests full-resolution screen-space reflections, with sky fill when traces leave the image. The renderer still uses conventional shadow maps. It does not request Lumen or Nanite.

### Delivered woodland build and walk

The ordinary Mac Development package uses `4d4bbe1379de3e5cf35298d6ec9545e80bfd6960`, stock UE 5.9.0 CL 61469031, Apple Silicon and Metal SM5. Both targets built. The editor commandlet reported 19 warnings and no errors during import. These cover transient scale, asset renaming and the SM5 fallback. The cook completed 986 packages with no reported warnings or errors. The copied package passed signature verification. The sizes and SHA-256 digests of all 65 output files match the receipt. The interactive editor signature issue is separate from the commandlet and package. Windows remains untested.

The seed 73 opening now has 4,096 scenic placements. It contains 514 query trees, 22 decorative bank trees, 378 boulders, 368 ferns, 105 shrubs and 2,709 meadow clumps. The saved map outside scenery and the trees used for pointer and camera queries each matched the corresponding river opening by hash. The extra hills, scree and understory beyond the map are client decoration. Existing saves retain their placement lists.

The local folder is `~/Documents/ChatGPT/OpenLegend-art/2026-12-17-main-canopy/`. Keep PostgreSQL available on port 5432 and leave 3237 free. Double-click `Play Main.command`, keep Terminal open and choose **Sign in**. This requests 3840 × 2160 in a window. The two alternatives request 1920 × 1080 and 6016 × 3384. They use the same dedicated save and start the same local Rust server with paid AI disabled. Choose **Detailed** for **Shadow quality**. The delivery save opened at revision 1, sequence zero, independently of the play checks. The scripts passed shell syntax checks. The desktop window was not exercised.

Open `study/review/Compare.html` for nine paired views and the recordings. Keep the river delivery alongside this folder for its half of the comparison. The route, map counts, game logs, timed clips, capture index and original images stay private. The four new clips have 105 lossless source frames in the separate archive named in the local readme. The viewer loaded all nine pairs, full-resolution images and four embedded videos.

- The packaged background driver ran the full route at 1920 × 1080, 100% screen percentage and Detailed shadows. The five display comparisons match the previous package at minute 40 in the clearing and by the water. The live sunset and midnight clips remain evidence from the earlier river pass. The new lighting needs a continuous recording of both transitions. The long run stopped after a successful deck rejoin. Two local save timeouts, long steering delays and two high-resolution capture timeouts limit further play checks under the current load.
- The player crossed Main NW and returned, followed the track to the Watchpost and entered. A local PostgreSQL write to history timed out. The server reported a failed save and refused a write on shutdown. Reopening read revision 457, sequence 12,204. Signing back in returned to the Watchpost. During heavy input lag the player also used **Walk here** to follow the eastern woods, turn west near the southeast boundary and return via the southern bend, South meadow, East clearing and Western supplies. The final stop at the water was near (17.1, 81.1). The exact deep-water limit was inconclusive on this run.
- The building preview showed an occupied patch and insufficient materials on clear ground. No placement was committed. After returning to the hearth, a map destination under the lookout reached ground level. Approaching the ramp from the south on foot reached the deck and the crate highlighted. The save reopened at revision 1,622, sequence 46,614. A fresh client returned to the deck with the displayed clock following live time.
- The first 3840 × 2160 run paused at the hearth after a second five-second PostgreSQL statement timeout. The paused light and camera comparisons are labelled in the viewer. Reopening read revision 37, sequence 463. The next 4K walk crossed the ford, looked up the slope and along both banks and closed normally. Two separate 6016 × 3384 launches rejoined at the ford. Each captured a full gameplay frame before the next readback exceeded the driver's 20-second limit. Both server saves reopened. These were partial routes.

### Frame times and visual limits

The same M1 Pro with 32 GB ran both packages. The background driver caps the client at 15 fps. These are individual frame-time overlay readings in milliseconds. Reading back PNGs is expensive. Multiple settings and assets changed together. The desktop launcher omits this cap.

| View at 1920 × 1080 | River | Woodland |
| --- | ---: | ---: |
| Clearing near noon | 66.77 | 121.29 |
| Facing the deck | 71.99 | 80.21 |
| Facing the ford | 73.33 | 77.93 |
| Recording the approach, frame 12 | 216.99 | 290.88 |
| Median interval between captures | 293.88 | 381.49 |
| 95th percentile interval between captures | 341.16 | 472.64 |

The live 4K far bank, uphill and river views read 112.38, 94.30 and 166.34 ms. The two 6016 views read 71.92 and 165.77 ms. Steering stalls and timeouts limit these comparisons. There is no uncapped performance result. The [stock engine issues](../../../docs/projects/unreal-engine-5-9-upstream-evidence.md) with the windowed renderer and four animation kernels remain open.

At the ford the new canopy overlaps the rubble and casts broken shade. At the bend the bright bank and tree reflections separate as in the Wharfe photos. The near water edge can still look angular. Trunks project into the river near its outlet. A smooth area of hillside shows through the trees. The [Crimson Desert frame](references.md) has more distinct layers of light through distant woodland. At the Watchpost the opening reads from the road, but the roof and yard lack the layers in the Pax Dei approach. Compared with Gordale, isolated pillars still have nearly vertical sides and short seams. Repeated trunks, gaps between grass clumps, deep night shade, fallback bodies and the illustrated player are conspicuous. [AD09](../../../docs/maintainers/art-direction.md#ad09--landscape-and-asset-comparisons) remains open.

## Hearth to the ford

Rebuild this approach in the same game, using the previous woodland walk as the comparison. Keep the original public water, crossing, elevation and wood queries. Frame the opposite ridge from the shoulder, carve a limestone face and its fallen shelves, open gaps between the trees and join the taller meadow to low flowering grass. Use the displayed sun to light the cloud volume, landscape, foliage and water. Judge it on the full-resolution Mac game from the hearth, along the approach and from both lips of the crossing. The character and Windows are outside this pass.

### Ford materials and reproduction

The [public map index](../../../assets/locks/outdoor-materials.json) selects `sha256-0f922c10a8168bfa01d030df4c8a99368c2d7876a89995a6d9ba87dfb93c55a2` on the development selection `development-ford-materials`. I verified all 18 public objects, totalling 67,629,639 bytes, against the staged files. The earlier development selection is unchanged. The first 17 maps and the source meshes are the woodland inputs above.

- [Poly Haven Fir Tree 01](https://polyhaven.com/a/fir_tree_01), [CC0](https://polyhaven.com/license). From the [file list](https://api.polyhaven.com/files/fir_tree_01) use the 2K PNGs for `twig_diff` and `twig_alpha`. Check their supplied MD5 values `bd7f5c680f105a4c78a64fe8722f3aba` and `1d93929d869e5539ec245ae3eddb7243`. Combine them as shown below. Use the exact indexed PNG for a repeat cook, as compression libraries can emit different bytes.
- [Crown geometry](../../../apps/unreal/tools/crown.py) builds small leaf sprays and twigs on the released birch and broadleaf wood and uses the fir atlas for the conifer. The original solid wood remains the sole tree geometry for picking and camera obstruction. The bank tree uses the released Tree Small 02 geometry. [Field grass](../../../apps/unreal/tools/field_grass.py) generates low blades and a flower variant in metres. The importer uses a second UV for plant motion and masking.
- [Shelves](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendShelves.cpp) generate from existing boulder anchors. The [outer hills](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendHorizon.cpp) use the crossing and outlet positions. The stone uses the same Mossy Rock scan and a different exposed face tint. The [river](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendRiver.cpp) passes the connected shallow crossing to the ground shader and grass placement. Decorative geometry never supplies collision or navigation.
- Unreal 5.9 provides Sky Atmosphere and the engine's Simple Volumetric Cloud material. These ship inside the cook subject to the engine license. The cloud material, game frames and reference photos are excluded from the CC0 release.

```sh
ffmpeg -v error -threads 2 -i fir_tree_01_twig_diff_2k.png -i fir_tree_01_twig_alpha_2k.png \
  -filter_complex '[0:v]format=rgb24[diff];[1:v]format=gray[alpha];[diff][alpha]alphamerge,format=rgba' \
  -frames:v 1 -compression_level 9 -threads 1 fir_tree_01_twig_2k.png
```

### First 4K review

The first complete package in this pass, `c37062528ae790364c9ff8930b1678ca2c212427`, loaded the ordinary Main spawn. I switched to shoulder, walked west, crossed the gravel bar, looked along both banks and returned. The isolated world reopened at revision 223 and sequence 6,861. Single overlay readings were 117.17 ms facing the ford, 115.09 ms on approach, 114.12 ms at the far bank and 131.07 ms looking back into the clearing. The sky was visible, but the new rock wall was mostly hidden. The pale, rounded rock shelves had a sapling emerging through them. The low grass looked like sparse dark bristles.

I moved the off-map cliff forward, retained the gap through the trees and added ground cover to the lower slopes. Fractures now use separate face normals. The shelves are darker and their footprints exclude decorative tree roots. Low grass has broader blades, more sky-facing normals, more coverage and exposed flower tips. The ground and verge now share the curve of the route. Only shoulder perspective can tilt above level. The camera retains its existing obstruction check.

### Second crossing and corrections

In `35baa32c904e5c4df5a3cc71e08e10050468a663`, the upper cliff caught sunlight and the darker stone was visible from the hearth. The same ledge rhythm continued too far up the face. The near bank looked cropped down to a texture even beside the trail. At 3840 × 2160 the overlay read 144.15 ms facing west from the hearth, 134.85 ms across the water and 181.37 ms back at the clearing. The world reopened at revision 166 and sequence 4,921.

The placement mask treated the continuous solid base under walkable ground as an obstacle. It now excludes individual solid tile footprints. The verge has finer blades. The cliff crest dips between broken faces and the exposed stone has sharper changes in light at its joints. The import keeps more triangles on all decorative meshes, including trees, rocks and ferns. At a projected screen size of 0.06 the requested fraction is 58% in place of 12%. This spends more on middle-distance silhouettes. It leaves the wood used by the camera and pointer unchanged.

The default shoulder view backs off from 2 to 2.88 metres and looks down two degrees. Drag up to look nine degrees above the horizon. The higher framing gives the crown, cliff and sky space above the bar. The opening camera still starts overhead. One movable sun lights the volume clouds and surface. Five shadow cascades, short contact shadows, anisotropic filtering and a higher weight on the latest frame preserve detail on the leaves as the camera turns. The river still uses the existing reflection path.

### Ford package and walk

The Mac Development cook at `213102743bbb8effd597ac1c564dceea82154b36` used the stock UE 5.9.0 CL 61469031 launcher engine, Entry and the same seed 73 Main opening as the woodland build. On this M1 Pro Mac with 32 GB, the commandlet imported art with zero errors and 19 warnings. The cook covered 1,002 packages with zero errors and zero warnings. All 65 outputs on both the local and external volumes matched the receipt by size and SHA-256. Signature verification passed. The [Metal and editor limits](../../../docs/projects/unreal-engine-5-9-upstream-evidence.md) remain. The four animation kernels still log threadgroup memory errors on Metal SM5. The windowed editor and uncapped desktop play were not used. Windows and character art are outside this pass.

I used the background Mac driver on a signed disposable copy of the packaged app, a fresh user profile, local sign-in and the ordinary Rust server. The driver limits rendering to 15 fps and fixes the render scale at 100%. The logs show quality level 3 including foliage, effects, textures and Detailed shadows, with a 4096 cascade limit. The 4K clock was held at 12:47 for the walk and the 6016 clock at 12:52. The same display control gave the 4K sunrise, noon, afternoon, dusk and night comparisons on the east side.

At 3840 × 2160 I entered next to the hearth, switched to shoulder, turned west, walked to the water, crossed the bar, checked the map and both directions of the river, then returned to the clearing. I crossed again for the recording. The server reopened at revision 303 and sequence 11,498. A fresh client rejoined on the west lip and its map marker matched the final pre-quit position. The 6016 × 3384 walk entered at the hearth on a separate copy, crossed, looked along the water and came back to the targets. That database reopened at revision 166 and sequence 5,086. Neither reported a failed save. The earlier timeouts remain unexplained. These walks cover the rebuilt stretch. They do not repeat the rest of the earlier loop or a committed building change.

| Sample in the game, milliseconds per frame | 3840 × 2160 | 6016 × 3384 |
| --- | ---: | ---: |
| Hearth facing the ford | 161.71 | 303.26 |
| Crossing or far bank | 142.80 | 308.30 |
| Heading back toward the targets | 160.21 | 358.32 |

These are individual overlay readings. The previous woodland far bank was 112.38 ms at 4K. Camera framing, cloud cover, time and machine load vary. The change cannot be attributed to one setting. The 4K outbound recording has 36 lossless source frames at 664 ms median and 977 ms 95th percentile spacing. The return has 18 at 595 and 855 ms. Copying the full frame stalls the client. The videos keep the measured timing, with one hold at the end. Playback is visibly uneven.

The worn line, partly shaded grass, separate fallen shelves and patches of bright sky are easier to find from the hearth. The [Crimson Desert cliff](https://s1.pearlcdn.com/cd/brand/media_GLOBAL/2026/04/02/78c62c8e6cc20260402103125374.jpg) has less regular layering and more variation in the rubble. Compared with the [meadow view](https://images.cgames.de/images/gsgp/226/crimson-desert-spaziergang_6408614.jpg), our distant ground loses texture quickly. Some fine branch tips flatten into planes against the sky. The exposed strip below the crest, evenly curved beds, repeated trees in the water, straight edge of the shallow bar, sparse yard and dark night shadows remain visible. The [art comparison](../../../docs/maintainers/art-direction.md#ad09--landscape-and-asset-comparisons) stays open.

### Live sunset and midnight

A fresh session rejoined the ford. I crossed back to the east side and kept the camera still with the clock unlocked. The sunlight moved behind the ridge, leaving a pink cloud lit at 17:06. The sky faded between 17:53 and 18:08. The route stayed visible as the face above it darkened. A 32-frame 4K recording showed Day 1 at 23:53 through Day 2 at 00:19. Frames 8 and 9, numbered from zero, show 23:59 and 00:00. I saw no flash in the scene. A grid sampled every 17 pixels across the central view had a mean green value between 20.65 and 20.77 out of 255 over the clip. This only checks for a large brightness jump. Individual frames between captures are unobserved. The server reopened at revision 960 and sequence 36,306.

### Playing the ford build on this Mac

The game runs from the local folder. Connect **Extreme SSD** for the comparison viewer. Leave the Mac's local PostgreSQL service listening on port 5432 and port 3237 free. In `~/Documents/ChatGPT/OpenLegend-art/2026-12-17-main-ford/`, open `Play Main.command` for 3840 × 2160, or `Play Main at 6016.command` for 6016 × 3384. The desktop may limit the requested window size. Leave Terminal open and choose **Sign in** in the game. Press **X** once, hold the right mouse button and turn west to put the pale path between the trees. Use **W** to follow the bar to the opposite bank. **M** shows your location. Quit the game to save. The launcher starts a local Rust server with paid AI disabled and uses the dedicated `openlegend_ford_8c67` database. Its starting state reopened at revision 1, sequence 0. The play checks used disposable copies. I checked script syntax, mount, receipt and signature verification separately from offscreen play.

The external folder is `/Volumes/Extreme SSD/OpenLegend-art/2026-12-17-main-ford/`. A second copy in `Open Legend Mac.sparseimage` preserves Mac permissions and signatures on the external drive. The launcher mounts that image when the local app is absent. The final captures live in `Views/`. The original recording frames and timing are in `Capture originals.tar`. Keep both the SSD name and the earlier local woodland folder unchanged. Open `study/review/Compare.html` in the new local folder for the paired views, clips, live samples, hour studies, source links and capture index. These are local development files. Only the CC0 map set was published.

## Tree and ground comparison

On December 18, 2026 the comparison used the same seed 73 Main release as the December 17 ford package. The release contains 192 broadleaf trees, 175 conifers, 147 birches and 22 decorative bank trees. Additional trees grow outside the playable area. Rust still owns the terrain, crossings and traversal. The game chooses each visible tree from its family using the position of its trunk. Changing a neighbouring tree or loading the world again leaves the choice stable.

The private Mac Development cook selects eight trees from Fab. While waiting for the license decision I prepared an interim set of Tevy trees. The final selection replaces every tree family with Fab models, including those along the banks and outside the playable area. Three invisible wood meshes keep the released camera and cursor geometry for the 514 original query trees. Their branches can differ from the visible branches. The bank trees and backdrop have no query mesh. The existing rule still removes decorative bank saplings that would overlap the water or stone. The public cook retains its published models.

The previous turf crossed abruptly between bright leaf detail, exposed stone and bare soil. Some of the verge accepted or skipped whole cells. The new turf uses a common base under leaf detail. Earth, litter and wet stone blend over that base. Fine grit stays in the colour range of the tread. Grass placement interpolates soil and canopy between cells, samples the rendered riverbed and uses staggered rows with independent seeds. Growth stays short on the worn line and gets taller at the edges. Structure and solid-surface exclusions still apply.

### Recreate the local tree inputs

For this eight-tree comparison, run both conversion and packaging from revision `c11d70ab6005269a9d8408a0be10595453735580`. The [scanned meadow and cliffs](#scanned-meadow-and-cliffs) require a different input set.

The private folder is `/Users/mzw/Documents/ChatGPT/OpenLegend-art/2026-12-18-main-forest/`. The approved free downloads use the [Fab Standard License](https://www.fab.com/eula). The archive list, exact URLs, hashes and selection are in `sources/fab/source-manifest.json`. Keep the source, archives and intermediate conversions private. No Fab source is published to the game asset store or checked into Git. The source for each row below is the listing's standalone download.

| Source | Selection in this cook |
| --- | --- |
| [Quixel Megaplants, listed as European Hornbeam](https://www.fab.com/listings/43679e75-6ed0-4b03-9288-9e2bc49376d2) | The USD archive delivered English Oak Forest. Its C and A trees produced Oak A and B. |
| [Quixel Silver Birch](https://www.fab.com/listings/94262633-61ed-4f4b-993e-dbc24af3e6ba) | A and C produced Birch A and B. |
| [Quixel Baltic Pine](https://www.fab.com/listings/a2b04e81-5075-479f-a9d2-4940022f330a) | A, B and D produced a spreading pine, a high crown and a shorter form. |
| [Realistic Beech Tree by ulnkaa](https://www.fab.com/listings/b9989d64-2414-41df-89a9-55111e85ca63) | Converted GLB named `fbx.glb`, with four 2K textures and the original tangent frames. |
| [Tevy CC0 1.0](https://tevy.dev/) | European beech maps for oak, silver birch for birch and Scots pine for Baltic pine. The Quixel USD preview materials contained flat colours without texture files. |

The USD conversion uses the original trunk and branch transforms. It simplifies each branch prototype before placing copies, retaining the living crown without requiring experimental Nanite foliage. Leaf surfaces supply the card positions and silhouettes. Clusters of pine needles become crossed textured shoots. The static meshes use the game's existing wind, with leaf alpha coverage preserved in texture mips. The separate Quixel beech archive and the opaque spruce candidate are unused.

Set `source` to the private folder and `work` to a fresh private directory outside the checkout. For the CC0 maps use the retained `sources/decoded/` or obtain `https://tevy.dev/models/<slug>/v1/lod0.glb` with `slug` set in turn to `european-beech`, `silver-birch` and `scots-pine`. Check against `sources/decoded/tevy-conversion.json`. With glTF Transform 4.5.1 and Khronos KTX Software 4.4.2 on PATH, run these commands for each GLB if rebuilding the texture inputs.

```sh
mkdir -p "$work/decoded/$slug"
gltf-transform ktxdecompress "$source/sources/open/$slug.glb" "$work/$slug.glb"
gltf-transform dequantize "$work/$slug.glb" "$work/decoded/$slug/$slug.gltf" --vertex-layout separate
```

Extract the three selected USD archives into `$work/usd` with their foliage layers beside the tree files. Use Python 3.11.8, usd-core 26.11, NumPy 1.26.4, SciPy 1.17.1, Pillow 10.2.0 and fast-simplification 0.2.0. Run from the checkout. If you rebuilt the maps, replace the `maps` assignment below with `maps="$work/decoded"`.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
maps="$source/sources/decoded"
python3 -B apps/unreal/tools/prepare_fab_beech.py "$source/sources/fab/fbx.glb" "$work/woodland/beech"
python3 -B apps/unreal/tools/prepare_megaforest.py "$work/usd" "$maps" "$work/woodland" oak-a oak-b birch-a birch-b
python3 -B apps/unreal/tools/prepare_fab_pine.py "$work/usd" "$maps/scots-pine/scots-pine.gltf" "$work/woodland" pine-a pine-b pine-c
```

The command below packages the freshly converted trees. To reuse the retained trees, skip conversion and pass `--woodland-source "$source/woodland"` instead. Each tree directory contains one glTF, a binary buffer and four PNGs. The [package tool](../../../apps/unreal/tools/package.py) checks the staged inventory of sorted relative names, lengths and SHA-256 values and records its digest, species mapping and credits in the receipt. Use a fresh output location and the previously verified local outdoor maps.

```sh
python3 -B apps/unreal/tools/package.py --engine '/Users/Shared/Epic Games/UE_5.9' \
  --development --origin http://127.0.0.1:3237 --world ue-preview \
  --outdoor-source "$source/../2026-12-17-main-ford/runtime" \
  --woodland-source "$work/woodland" --output "$work/build"
```

### Checking the tree silhouettes in the game

The first Mac package with Fab art (`80622565d`) crossed the ford and returned, but the upstream view showed scattered leaves above almost bare birches. Interchange had enabled Nanite while importing dense meshes. Main uses conventional meshes on Metal SM5. The automatic fallback for Birch A had only 2,670 triangles after import, down from 114,622. Oak A had 2,478, down from 111,247. A successful source import alone missed this.

The [scenery importer](../../../apps/unreal/tools/import_current_art.py) now switches the selected trees to conventional meshes before making distance levels. Look for `Tree render triangles` in the import log. The close level retained all eight prepared shapes, from 70,868 triangles for the beech to 114,930 for Birch B. Birch A has 114,622, 66,481 and 22,925 triangles at the three levels. These are per-mesh render counts after import. The screen size and view determine what actually draws. The USD conversion itself still removes fine twigs and uses a subset of the original leaves.

The earlier grass study also exposed a loss of contrast in the short turf around the hearth. The final material centres the fine contrast on the measured linear brightness of the grass scan. Small changes in the soil edge and grit break up the worn clearing without shifting the water or tree locations. The study inputs and intermediate import records are kept privately under `sources/study`.

### Packaged Mac comparison at 6016 × 3384

The control used `213102743bbb8effd597ac1c564dceea82154b36`. The new Development game on `codex/main-outdoor-scene` used `c11d70ab6005269a9d8408a0be10595453735580` and woodland inventory `664d47d8f507535989245420df2876f31b59eef22e1cd62e507fb2d112d90f3a`. The editor import recorded zero errors and 19 warnings, including the existing skeletal body, import naming and shader platform warnings. The cook reported zero errors and zero warnings. All 66 installed package entries matched the receipt and the app passed strict code signature verification.

Both walks used the packaged game through the offscreen Mac playtest driver on the same 32 GB Apple M1 Pro, UE 5.9.0 CL 61469031, Metal SM5, 100% screen percentage, Detailed shadows with a 4096 cascade limit and foliage quality 3. Each used a separate fresh copy of the same Main opening. Both signed in normally, spawned by the hearth, turned west, walked through the shallows, turned upstream, faced east and crossed back. The midday previews read 12:52 before and 12:48 after. Holding the light did not pause the world. At this speed the return required repeated movement input. Stops and camera turns are close, with small differences in position, wind, shadows and moving NPCs.

The elevated view shows a continuous brown centre and low grass at the edge of the trail. The short grass at the targets has more visible texture than in the interim study. Upstream, the leaves form crowns around the birch branches again. The elevated return view shows the player through the foreground pine with Nearby visible objects and Balanced strength. After walking past the hearth to the tree, the server reopened at revision 486, sequence 15793. A fresh client signed in at the same tree and stone by the bank in fading daylight. The second session reopened at revision 585, sequence 19228. The launcher's separate save still had revision 1, sequence 0.

The table reports individual on-screen frame times in milliseconds. The driver caps at 15 fps. These four readings are below the cap in both builds. They include varying system load and the cost of the higher tree detail is not isolated.

| Stop and view | Before | After |
| --- | ---: | ---: |
| Hearth, shoulder | 371.40 | 582.69 |
| West bank, elevated | 363.64 | 457.23 |
| West bank, shoulder | 273.78 | 646.07 |
| Looking back, shoulder | 488.17 | 1108.93 |

The trees read more clearly but steering is very slow and the new views still fall short of the game reference. Some distant turf and the clearing at the targets look too even. Close leaf silhouettes can look flat and the finest twig connections get lost. An existing upstream trunk still rises through open water. Both logs show the same four Metal compute kernel failures for threadgroup memory. This comparison did not measure uncapped desktop or Windows performance, redo the wider circuit or check committed construction.

In the private folder, open `Play Main at 6016.command` on this Mac, leave Terminal running and choose Sign in. The desktop can limit window size. The local PostgreSQL service must be running and port 3237 free. Right-drag to face west, walk with W and use X to cycle cameras. Open `study/review/Compare.html` for 13 pairs of original frames at seven stops, including the upstream shoulder view. The rejoin views are under `study/review/rejoin`. The full final walk and two intermediate capture sets are private archives under `/Volumes/Extreme SSD/OpenLegend-art/2026-12-18-main-forest/`, with a SHA-256 list. They are individual game frames and logs. No continuous movie was recorded for this tree comparison.

## Scanned meadow and cliffs

The next comparison uses the previous packaged forest as its control. The elevated view showed bright, short blades across the worn trail. The shoulder view showed dark continuous bands around both the ledges and the high wall. In the supplied references, the paths have exposed soil, the wildflowers gather in colonies, and the pale rock breaks into blocks and smaller falls. The approach, crossing and game cameras stay in their original positions.

Previously the centre of the path could retain 68% of candidate tufts and squash their height. The ground shader and scatter now share the curve and length of the worn approach. The centre clears to earth. A mix of grit and forest litter interrupts the turf and shows beneath sparse patches. The bank profile, tree cover, built footprints and stable patch noise constrain growth. Full-sized blades, low leaves and flower heads mix across the shoulders. Wind uses the imported height in metres. The shrubs on the far slope start at terrain samples. Each fallen stone along the high wall samples its own elevation. Lower cloud shadow strength and a change in high-sun lighting give the local canopy more contrast. The displayed clock still drives daylight.

### Restoring the private inputs

Keep the sources private. No Fab files belong in the development asset store. The private Development cook verifies all 47 models and imports the selected 18 tree forms and 24 ground models. The public recipe uses its own models. The [world recipe](../../../packages/domain/src/worlds/base/outdoor-art.json) pins the inventory and selects the models. Root coordinates select a slot in a tree list. Reordering or resizing a list can change trees elsewhere. Two of five tall conifer slots use `pine-b` for its high branches.

The four ground groups each follow six roles in [the scenery code](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendScenery.cpp). Preserve the order within grass, brush, stone and forest floor (trunk, stump, four mossy stones).

- [Black alder](https://www.fab.com/listings/9257b627-e37a-4112-82c7-4a99c1a8aec6), [goat willow](https://www.fab.com/listings/7186b73d-7bca-4095-b195-15f050262c64), [Norway maple](https://www.fab.com/listings/e789ad04-cf79-4973-adb0-85c794d77144) and [European beech](https://www.fab.com/listings/cefe5722-9c31-4aa2-9ee2-e5426610d5e6) contribute seven Quixel forms under the [Fab Standard License](https://www.fab.com/eula). The [broadleaf converter](../../../apps/unreal/tools/prepare_megaforest.py) uses the downloaded branch layouts and [Tevy](https://tevy.dev/) CC0 maps. Willow uses aspen maps and Norway maple uses sugar maple maps. The first eight forms, including the [Baltic pines](../../../apps/unreal/tools/prepare_fab_pine.py) and [finished beech](../../../apps/unreal/tools/prepare_fab_beech.py), are unchanged. The three additional Tevy forms are rowan, Norway spruce and young spruce.
- The [grass converter](../../../apps/unreal/tools/prepare_meadow.py) selects three grasses, low leaves, celandine and periwinkle. The [understory converter](../../../apps/unreal/tools/prepare_thicket.py) selects upright and seeded shrubs, fern, thornbush, sorrel and hazel. Those models retain their source dimensions. The [stone converter](../../../apps/unreal/tools/prepare_outcrop.py) fits three cliff faces and three detached mossy stones to the existing visual anchors. Stone keeps the source 4K base color, normal and roughness maps. Ground models use [Poly Haven](https://polyhaven.com/license) and Tevy CC0 assets.
- On the Mac, `~/Documents/ChatGPT/OpenLegend-art/2026-12-18-main-meadow/source-manifest.json` lists individual pages and the source records in the private archive. The archive includes licenses, originals, exact exports, per-family preparation records and the prior tree inputs. Its original 36 models (`private/sources/prepared-inventory.json`, 192 files) have digest `1b7d2c069b36ea31a74cf8fefc219490a58ce7811a43706b8aff03c3d9333a83`. Add the five trees and six forest floor models below before packaging.

Run from this checkout on the Mac with the existing development assets available. Mount `/Volumes/Extreme SSD/OpenLegend-art/SouthRidgeWood.bTTQbOOO/SouthRidgeWood.sparseimage` for the Poly Haven originals. Choose a fresh work folder on a volume that supports Mac app bundles. The previous outdoor maps stay in the ford workspace.

```sh
archive="/Volumes/Extreme SSD/OpenLegend-art/2026-12-18-main-meadow"
work=$(mktemp -d)
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
tar -xf "$archive/Private-sources.tar" -C "$work"
private="$work/private"
# Required by the inventory check, excluded from planting because of angular trunks.
trees="$HOME/Documents/ChatGPT/OpenLegend-art/2026-12-18-main-forest/sources/study/tevy"
for shape in aspen grey-alder scots-pine silver-birch european-beech; do
  ditto "$trees/$shape" "$private/meadow/$shape"
done
python3.11 -B apps/unreal/tools/prepare_outcrop.py --forest-floor \
  /Volumes/OLWood-bTTQbOOO/SouthRidge/sources "$private/meadow" --scratch "$work" \
  --blender /Applications/Blender.app/Contents/MacOS/Blender
python3 -B apps/unreal/tools/package.py --engine '/Users/Shared/Epic Games/UE_5.9' \
  --development --origin http://127.0.0.1:3241 --world ue-preview \
  --outdoor-source "$HOME/Documents/ChatGPT/OpenLegend-art/2026-12-17-main-ford/runtime" \
  --woodland-source "$private/meadow" --output "$work/build"
```

The woodland input adds Poly Haven’s CC0 [dead trunk](https://polyhaven.com/a/dead_tree_trunk), [stump](https://polyhaven.com/a/tree_stump_01) and [mossy rocks](https://polyhaven.com/a/rock_moss_set_01). Keep each 2K glTF, binary and referenced JPEGs together under its asset slug. Check the retained source folder against `SHA256SUMS`. The [converter](../../../apps/unreal/tools/prepare_outcrop.py) reduces the timber meshes and seats each scan 15% below its pivot. Keep the shapes and their order aligned with `woodland.field.Floor` and the [scatter code](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendScenery.cpp).

For a new conversion, use fresh output folders. See `sources/tree-prep/README.md`, `sources/grass/README.md`, `sources/shrub/manifest.json` and `sources/stone/README.md` inside the extracted folder. The three CC0 tree shapes from the meadow archive also have an offline recipe in `sources/retained/prepare_woodland.py` using the decoded inputs with `apps/unreal/tools` on `PYTHONPATH`. The cook checks the prepared inventory before importing. The original branch layouts are simplified and the foliage uses atlas cutouts. The render levels retain more of each small plant at walking distance. The tree silhouettes stay separate from the original query wood.

### Mac walk and comparison

The previous forest at `c11d70ab6005269a9d8408a0be10595453735580` and the meadow at `c3095682e4f1a2d5980a9cac2c4b435bb2cf84b6` use the same Main opening. The Mac Development build used UE 5.9.0 CL 61469031. Import reported 26 warnings and no errors. The cook reported zero warnings and zero errors. All 66 installed package entries matched the receipt and the app passed strict signature verification.

On the development Mac, open `~/Documents/ChatGPT/OpenLegend-art/2026-12-18-main-meadow/Play Main at 6016.command` with local PostgreSQL running. Keep Terminal open, sign in and face west from the hearth by dragging with the right mouse button. Walk with W and cycle the camera with X. The desktop can limit window size. The packaged playtest driver captured 6016 × 3384 offscreen at 100% on Metal SM5 on a 32 GB M1 Pro. Both builds used Epic quality, Detailed shadows and the 4096 cascade limit. Open `study/review/Compare.html` alongside the two image folders for 13 pairs and the original full-size PNGs. The earlier walk held 12:48. The new walk held 13:06 on the approach, 13:30 on the west bank and 13:26 on the return. The preview leaves the simulation running. These are nearby walking positions with differences in framing, sun and wind.

The walk began through sign-in at the hearth, crossed Main NW and returned to the targets by the hearth. A 75-second capture timeout interrupted the outward crossing. Rejoining the same running world placed the player across the shallows. The client exited with signal 9 on the return. The cause is unknown. The next client rejoined on the shallow bar and walked home. The comparison uses that return visit for the west-facing bar views. The server reopened generation `fd959263-a76e-4e0d-8f59-6c62647c3e39` at revision 967, sequence 30507. Two earlier attempts timed out on startup or capture. The gallery shows stills from three sessions in one world. It cannot establish continuity of motion.

| Frame time shown in game | Previous forest | Meadow |
| --- | ---: | ---: |
| Hearth, shoulder | 582.69 ms | 17,793.76 ms |
| Approach, elevated | 715.34 ms | 1,720.56 ms |
| West bank, elevated | 457.23 ms | 1,278.38 ms |
| West bank, shoulder | 646.07 ms | 456.36 ms |
| Facing home from the west bank, shoulder | 1,108.93 ms | 1,418.80 ms |

These readings include stalls during capture. They are individual overlay samples, unsuitable for an average or an estimate of the cost of any one model. Both builds logged four Metal compute kernel failures requesting 49,152 bytes of threadgroup memory against a 32,768-byte limit. Movement and input were severely delayed at full resolution.

A further run using the installed package reached the approach. A local copy of the driver allowed 240 seconds for a capture and 95 seconds for an input. A one-second sample during a long stall found the capture waiting for Metal to read the viewport back from the GPU. That observation leaves the earlier signal 9 unexplained. Walking input remained unreliable and this attempt stopped short of the crossing. After quit, the log shows shutdown in progress and the driver reported signal 9. Its shutdown deadline was 12 seconds. This separate world reopened at revision 836. The launcher still has its own untouched opening at revision 1.

The comparison uses `study/review/source.tsv` to map the new PNGs to raw BGRA frames under `views/` in `/Volumes/Extreme SSD/OpenLegend-art/2026-12-18-main-meadow/Walk.tar`. The archive includes the retries, logs, process sample and longer-timeout driver. Verify it with `shasum -a 256 -c Walk.sha256` in that directory. The gallery runs locally without the drive.

The worn track is visible from above all the way to the shallow water. From shoulder height the broadleaf crowns, low flowers and separate pieces of stone now break up the silhouette and the long dark bands on the old shelves. Compared with the supplied game frames, the open turf still has smooth patches, the high rim is too even and some dense conifers read as dark masses. The upstream trunk in open water remains visible. This comparison covers midday on Mac. The previous cycle and platform evidence has not been repeated with this recipe.

### Joining the hearth path to the ford

In the [meadow comparison](#mac-walk-and-comparison) the strip of packed ground ended abruptly behind the player. The planting and material both stopped wearing the strip 10.6 m from the ford, before the painted road began. Main's four connected shallow cells put the centre at (1.5, 11.5). Following the curve puts the first road cell at (14, 14), 12.5 m along the map X axis. That left nearly two metres for taller growth to close the gap.

The [planting pass](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendScenery.cpp) looks for two consecutive earth cells along the bend within the existing verge. It stops searching at water. The original fade stays in place if there is no join. Both ground meshes and the planting use the same point to start easing the trail out over the painted earth. The [surface material](../../../apps/unreal/tools/OutdoorSurface.ush) blends the weights where the two surfaces meet, filters the soil mask around each sample and varies the loam on a second, oblique axis. This costs three additional reads of the small terrain mask and one grain lookup per detailed ground pixel. The underlying terrain, water, supports and routes are unchanged.

The control is the meadow package at `c3095682e4f1a2d5980a9cac2c4b435bb2cf84b6`. The revised Mac Development package uses `7250ef70cfab27b30d8e26dcd5023842a9e06631`, UE 5.9.0 CL 61469031 and the [same private inputs](#restoring-the-private-inputs) with local port 3242. The two art receipts match, as do all 36 sets of triangle counts by detail level. The new import reported 0 errors and 26 warnings. The cook reported 0 errors and 0 warnings. All 66 installed entries matched the new receipt and the app passed strict signature verification.

Open `~/Documents/ChatGPT/OpenLegend-art/2026-12-18-main-blend/Play Main at 6016.command` on the Mac with local PostgreSQL running. Keep Terminal open and choose Sign in. The launcher has its own copy of Main at the opening. Turn west by dragging with the right mouse button. Click along the path to walk and use X to cycle cameras. The comparison is in `study/review/Compare.html` beside the two folders of full-size images.

The offscreen Development driver verified the signed copy and 6016 × 3384 viewport. The revised walk went from sign-in at the hearth to the west bank in one session, clicking the approach, the lip of the shallows and the opposite bank. The hearth, approach and west bank aligned with the prior elevated views to within the four-pixel sampling interval used to compare stationary scenery. The old shallow view came from the return leg at a slightly different angle. The preview was 13:26 throughout the new walk, versus 13:06 at the hearth and approach, 13:26 on the bar and 13:30 on the far side before. Both builds used Metal SM5 at 100% scale, Epic settings and Detailed shadows.

The ten pairs cover both cameras at the hearth, approach, shallows, west bank and looking back. Ground detail enlarges the same part of both originals. The square end by the targets and the strip of plants across the road have gone. The flowers still gather beside the path. The opposite bank keeps the pale gravel bar, ledges, tree silhouettes and shade. The separate shallow pool near the targets still has a regular outline. Changing that outline would be a water treatment.

On the 32 GB M1 Pro the overlay at the west bank read 1,298.34 ms elevated and 122.49 ms at shoulder height. At the hearth it read 1,316.51 and 755.20 ms respectively. These single frames include capture overhead and do not establish a speed change. Reading back the reverse view took over a minute. The local driver allowed 240 seconds for captures, 95 for input and 90 for shutdown. The same four Metal kernel errors remain. This was an afternoon walk on Mac. The client and server exited cleanly and the walk reopened at revision 518, sequence 17188. The launcher still starts at revision 1. The original raw frames, driver and logs are in `/Volumes/Extreme SSD/OpenLegend-art/2026-12-18-main-blend/Walk.tar` with `Walk.sha256` beside it. The gallery and game run without that drive.

### Shallow pool beside the targets

Main has four adjacent wading cells at X 17 and Z 15–18. The old river cross-sections left the ends of that strip square and the shallow gravel treatment made it look like part of the ford. The [river field](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendRiver.cpp) now keeps still shallows separate from the flowing runs. Near a pool it blends the squared distances to nearby cell centres, varies the edge and releases the wet or dry constraint between the centres. It uses the same profile for the ground, water and [decorative planting](../../../apps/unreal/Source/OpenLegend/Private/OpenLegendScenery.cpp). The signed shallow weight distinguishes still sediment from crossing gravel on both meshes. The pool remains long and shallow. The authored cells, support heights, collision, current and construction rules stay in place.

The [ground material](../../../apps/unreal/tools/OutdoorSurface.ush) offsets two scales of ground variation along different axes. This costs one extra grain read per detailed ground pixel. The [water material](../../../apps/unreal/tools/RiverSurface.ush) gives the still surface a clearer reflection and small wind ripples. The first Mac pass (`fabb68f93`) lost the pale rectangle but the edge read as a stain from shoulder height. The second pass (`1db1599ff`) adds a narrower band of damp soil, fragments of the existing stone scan at the waterline and a mixture of short grass and leaves. No new assets were needed.

A separate local calculation used both versions of the field with the Main tile data and the engine's noise function. The cell centres and quarter-metre offsets gave 127,588 in-bounds samples. All retained the expected wet or dry side. The signed distance, shallow weight and bed height at the 11,138 samples in flowing water and the ford matched the control. This checks the field math before the mesh is drawn.

In the elevated spawn views, the old ground pattern repeated at 1.84 m, or 566 pixels across the image. In two open grass strips the correlation of green minus red with the same strip shifted by that distance dropped from 0.57 in both to 0.13 and 0.08. The standard deviation stayed near 11 colour levels. These are local image measurements. The field beyond the targets still has broad stretches of short turf.

The Mac Development comparison uses UE 5.9.0 CL 61469031 and the [same private inputs](#restoring-the-private-inputs) as `7250ef70c`. The art receipts and triangle counts at all detail levels for 36 scenery models match. The final import reported 0 errors and 26 warnings. The cook reported 0 errors and 0 warnings. All 66 installed entries match the receipt and the app passed strict signature verification.

Open `~/Documents/ChatGPT/OpenLegend-art/2026-12-18-main-pool/Play Main at 6016.command` with local PostgreSQL running. Keep Terminal open, choose Sign in and look left from spawn to see the pool. The launcher uses port 3243 and a separate copy of Main at revision 1. Drag with the right mouse button to face the ford, click along the track and press X to cycle the camera. The game and `study/review/Compare.html` work from local storage. The twelve pairs include the pool, hearth, approach, shallow crossing, west bank and reverse view. The pool has a separate close approach because it is behind the shoulder camera facing the ford.

The signed offscreen Mac client used 6016 × 3384 at 100% scale, Metal SM5, Epic quality and the existing 15 fps capture cap. The previous route frames come from the [hearth path walk](#joining-the-hearth-path-to-the-ford) at 13:26. The new client crossed to the west bank in one session at 13:19. The gravel bar remained visible and the path clear. The same tree obscures part of the elevated reverse view. The walk reopened at revision 332, sequence 11814. Separate visits from spawn recorded the pool at 13:10 before and 13:06 after. The revised client also walked into the pool and out onto the road. That save reopened at revision 188. These are afternoon previews with live simulation. The launcher save stayed at the opening.

On the 32 GB M1 Pro the overlay read 670.24 ms elevated and 88.82 ms at shoulder height at the hearth, then 1,060.46 ms and 104.34 ms at the west bank. These single frames include capture overhead. They do not establish a speed change. The same four Metal compute kernel errors occurred in both builds. The raw captures for this pass, driver and logs are in `/Volumes/Extreme SSD/OpenLegend-art/2026-12-18-main-pool/Walk.tar` with `Walk.sha256` beside it. The separate first iteration is in `First-look.tar` and `study/first-look`. This comparison does not extend the earlier evidence for other times of day or platforms.

### Breaking up the grid around the targets

The [pool walk](#shallow-pool-beside-the-targets) still showed straight banks, rows of broad green patches and nearly parallel path edges. The new visual shoreline bends and changes width independently. Circular constraints preserve the wet or dry side at the sampled points. The worn track and the grass placement follow the same bends, with separate widths for each shoulder and a fixed landing at the ford. The material samples soil, grass and litter in different directions, rotates their fine surface slopes with them and filters the painted earth across the grid. The private meadow adds low plants in irregular groups beside the targets. These are visual changes. Main still owns the water, elevations, crossings, construction and resources.

Across the same [Main samples](#shallow-pool-beside-the-targets), all 127,588 wet and dry classifications held. The 11,138 river and ford samples matched the previous distances, shallow weights and bed heights. At 10 cm intervals along the three metres between the first and last pool cell centres, the calculated water width ranged from 0.71 to 1.45 m, previously 0.88 to 1.19 m. These measurements precede mesh interpolation. The two strips of turf still vary in colour. At a horizontal shift of one metre the correlation went from 0.06 to 0.23 in one strip and 0.29 to 0.04 in the other. Neither revised strip peaked at a metre when compared with shifts of 0.9 and 1.1 m. The elevated views show less regular edges, with a broad area of short grass still visible beyond the targets.

Open `~/Documents/ChatGPT/OpenLegend-art/2026-12-18-main-verge/Play Main at 6016.command` with PostgreSQL running locally. Leave Terminal open and choose Sign in. The local server uses port 3244. Look west from the hearth with the right mouse button, click along the path and across the light gravel, and cycle views with X. The launcher has a separate opening save. The gallery in `study/review/Compare.html` beside the launcher includes the original PNGs, a divider and side-by-side pairs for both cameras. The detail links show the pool, the turf beside the targets and the path from spawn.

The Mac Development package at `a0cf6f1c9` uses UE 5.9.0 CL 61469031 and the [same private inputs](#restoring-the-private-inputs) as `1db1599ff`. The art inventory and triangle counts for all detail levels of 36 models matched. The import reported 26 warnings and no errors. The cook reported no errors or warnings. All 66 installed files matched the receipt and the app passed strict signature verification.

In the signed offscreen game, the player walked from sign-in to the west bank in one session. The save reopened at revision 321, sequence 11181. A separate trip entered the pool and returned to the road, then reopened at revision 180. Both builds used Metal SM5 at 6016 × 3384, 100% scale, Epic quality, Detailed shadows and a 15 fps capture cap. The afternoon preview was 13:19 before and 13:23 after on the route, 13:06 before and 12:53 after at the pool. People, clouds and wind can move. All 12 pairs aligned at the four-pixel interval used to compare scenery edges outside the central third and outer margins. The same tree partly hides the elevated view back across the ford.

On the 32 GB M1 Pro the overlay showed 695.23 ms elevated and 107.98 ms at shoulder height at the hearth, then 772.27 ms and 92.64 ms at the west bank. These single frames include capture overhead and do not establish a performance change. Both packages logged the same four Metal compute kernel errors. This pass covers the Mac afternoon walk only. The raw views, driver and logs are in `/Volumes/Extreme SSD/OpenLegend-art/2026-12-18-main-verge/Walk.tar`, verified against `Walk.sha256` beside it.

### Larger patches of grass and earth

This pass compares the [curved pool](#breaking-up-the-grid-around-the-targets) at `a0cf6f1c9` with the Mac Development package at `786d0b4c1`. It uses the [same sources](#restoring-the-private-inputs). The two extra views marked Earlier start with the straighter pool at `1db1599ff` shown in the review image.

The opening seed places overlapping patches with long diameters of 4–12 m. Two angled samples bend the boundaries across the field. Near those boundaries fine grain and relative surface height determine where the grass, litter and stone show through. The [bake](../../../apps/unreal/tools/render_world_art.cjs) estimates relief from the three DirectX normal maps. It produces a 1024 × 1024 mask, independent of the original 2K scans. The [material](../../../apps/unreal/tools/OutdoorSurface.ush) varies each scan's starting point and blends up to three offset samples using smooth weights. The pixel footprint used to filter each scan comes from its continuous coordinates. The path still meets the same gravel bar. The pool outline, plants, collision, elevations and server did not change.

The first Mac import exceeded the Metal SM5 limit by one sampler. Sharing the wrapping filter between the two linear masks kept all inputs. The final import reported 26 warnings and no errors. The cook reported zero errors or warnings. The mask was identical across the standalone bake and both imports. The 66 installed files matched the receipt, the app passed strict signature validation and all detail levels of the 36 scenery models retained their triangle counts.

Run `~/Documents/ChatGPT/OpenLegend-art/2026-12-19-main-ground/Play Main at 6016.command` with local PostgreSQL active. Keep Terminal open, choose Sign in, look west with the right mouse button and click along the track and across the bar. X cycles cameras. The launcher uses its own opening save on the local server at port 3245. The adjacent `study/review/Compare.html` has both cameras at the pool and five stops from the hearth across Main NW. Use the divider or open the paired original PNGs. The pillared clearing, ground below the path and litter along the verge have separate detail views.

The signed Mac Development client ran offscreen on UE 5.9.0 CL 61469031, Metal SM5 at 6016 × 3384, 100% scale, Epic settings and Detailed shadows. The route ran in one session from sign-in through the crossing to the west bank. The save reopened at revision 245, sequence 7826. Another trip entered the pool and returned to the path, reopening at revision 189. The launcher stayed at revision 1. The daylight previews were 13:23 before and 13:18 after on the walk, 12:53 and 13:00 at the pool. The earlier straight pool used 13:06. All 12 main pairs aligned within the four-pixel interval used to compare image edges away from the player and outer margins.

The open grass above the pillar and below the path reads as broad areas of cover without the former rows of rectangles. Short turf is smoother in some areas. In two strips at spawn, the median brightness difference between pixels two positions apart fell from 5.56 to 5.06 and 7.21 to 6.50 on a 255-point scale. The material mix also changed in those strips. In shoulder views the same measure rose from 2.93 to 3.07 on the hearth path and fell from 3.21 to 2.93 on the approach. These local observations in `study/texture-detail.txt` and `study/ground-crops.txt` cannot establish uniform sharpness across the world. A tree still partially blocks the elevated reverse view.

With the 15 fps capture cap on the 32 GB M1 Pro, single frames at the hearth read 338.77 ms elevated and 74.24 ms at shoulder height. West bank frames read 457.72 ms and 79.49 ms. These include capture overhead. The extra samples increase shader work and the readings cannot establish a speed change. Both builds logged the same four Metal compute kernel errors. The walk covers the afternoon on Mac only. The driver, logs and raw frames are in `/Volumes/Extreme SSD/OpenLegend-art/2026-12-19-main-ground/Walk.tar`, verified against `Walk.sha256` beside it.

### Removing the short ground repeat

The [larger ground patches](#larger-patches-of-grass-and-earth) still showed rows in the open soil beside the pillar. The [terrain material](../../../apps/unreal/tools/OutdoorSurface.ush) repeated its smallest grain every 43 cm, even where the larger masks had no straight edges. Mac build `ae2322c0e` replaces that tile and the two intermediate soil tiles with four scales of continuous noise. Their positions determine both height and slope. Bands fade as the camera loses the ability to resolve them. The long bends, 4–12 m patches, scan blending and [art sources](#restoring-the-private-inputs) stay in place. The baked mask matched the previous file byte for byte. No collision, water geometry, placement or world data changed.

With local PostgreSQL running, open `~/Documents/ChatGPT/OpenLegend-art/2026-12-19-main-grain/Play Main at 6016.command`, leave Terminal open and choose Sign in. This copy uses local port 3246. The adjacent `study/review/Compare.html` pairs the previous package at `786d0b4c1` with this one. Both games ran offscreen at 6016 × 3384, 100% render scale, Epic settings and Detailed shadows on UE 5.9.0 CL 61469031, Metal SM5. The new import had the same 26 warnings and no errors. The cook had no warnings or errors. The signature, 66 installed files and triangle counts at all detail levels of the 36 scenery models checked out.

The 378 × 452 screenshot matched a region of the elevated pool view starting at x 69, y 712. Both panels of `study/review/crop.png` match the corresponding 1301 × 1554 source pixels exactly. In the original strip of unobstructed ground, the pattern lined up with itself when shifted 130 pixels left and seven down, or eight right and 81 down. Across the full crop, after filtering out broad brightness changes, correlation at those offsets fell from 0.098 and 0.100 to −0.012 and 0.002. The strongest remaining peak beyond 38 pixels was 0.029. On the original unobstructed strip the correlation with the old projected grain fell from 0.302 to −0.008 in its lower half. Run `study/measure.py` with Python 3, NumPy and Pillow to reproduce `study/grid.txt` from the original PNGs.

I could no longer see the rows in this patch. Median brightness difference over two horizontal pixels rose from 5.93 to 6.14 on a 255-point scale. Three shoulder samples at the pool, hearth and approach fell from 3.36, 3.07 and 2.93 to 3.22, 3.00 and 2.79. These observations in `study/texture-detail.txt` describe local contrast only. Both walks used the 13:18 daylight preview. The separate pool trips used 13:00 before and 12:58 after. All twelve pairs aligned within the four-pixel sampling interval. The elevated reverse view still has a tree in front of the crossing.

The walk from sign-in through the ford to the west bank ran in one session. Its save reopened at revision 245, sequence 7556. A separate trip into the pool and out onto the path reopened at revision 166. The launcher retained revision 1. On the 32 GB M1 Pro with the 15 fps cap, sample frames at the hearth took 343.76 ms elevated and 91.35 ms at shoulder height. The west bank read 432.46 ms and 77.58 ms. These include capture overhead and cannot isolate the cost of the extra shader arithmetic. Both builds logged the same four Metal compute kernel errors. The raw captures, driver and logs are in `/Volumes/Extreme SSD/OpenLegend-art/2026-12-19-main-grain/Walk.tar`, checked against the adjacent `Walk.sha256`.

### Restoring detail at shoulder height

The [previous build](#removing-the-short-ground-repeat) removed the 43 cm repeat with world-space simplex noise. Comparing the same close views revealed a small loss of contrast in the soil. Mac build `9344e37c2` keeps the continuous grain and [existing scans](#restoring-the-private-inputs). The [terrain material](../../../apps/unreal/tools/OutdoorSurface.ush) compares leaf litter with a coarser sample at each of its three existing offsets. It limits the colour adjustment to 16% and uses more of the scanned surface slopes. The packed path uses up to 49% of the forest-floor normal instead of 31%. Both effects fade with the area of ground a pixel covers and at grazing angles. This adds up to three colour samples per ground pixel. The broad mask matched byte for byte and no geometry, placement, water rules or simulation data changed.

With local PostgreSQL running, open `~/Documents/ChatGPT/OpenLegend-art/2026-12-19-main-detail/Play Main at 6016.command`, leave Terminal open and choose Sign in. The private launcher uses port 3247. The adjacent `study/review/Compare.html` opens at the hearth in shoulder view. It pairs build `ae2322c0e` with this one at six stops from both cameras. The panels in `shoulder.png` and `crop.png` matched the original RGB pixels. The walk used the 13:18 daylight preview before and 13:21 after. Separate pool visits used 12:58 and 13:06. All 12 pairs aligned within the four-pixel sampling interval. People and shadows can differ. A tree still partly blocks the reverse elevated view.

At shoulder height the twigs and grit read more clearly. The median absolute brightness difference over two horizontal pixels rose from 3.00 to 3.86 at the hearth, 2.79 to 3.64 on the approach and 3.22 to 3.57 beside the pool on a 255-point scale. The same samples before removing the grid measured 3.07, 2.93 and 3.36. The elevated pillar patch went from 6.14 to 6.07. The old rows remained absent there. Correlation at the two original shifts stayed close to zero, changing from −0.0116 and 0.0019 to −0.0119 and 0.0021. These local contrast and repetition measurements do not assess sharpness throughout the scene. Reproduce them from the PNGs with Python 3, Pillow and NumPy using `study/measure-detail.py` and `study/measure.py`.

The packaged Mac Development client ran offscreen on UE 5.9.0 CL 61469031, Metal SM5 at 6016 × 3384, 100% scale, Epic settings and Detailed shadows. The route ran in one session from sign-in across Main NW to the west bank. That save reopened at revision 389, sequence 13993. The pool trip returned to the dry path and reopened at revision 169. The launcher remained at revision 1. The import reported 26 warnings and no errors. The cook reported no warnings or errors. All 66 installed files matched the receipt, the signature passed and the 36 scenery models kept their triangle counts at every detail level.

With the 15 fps capture cap on the 32 GB M1 Pro, the hearth read 455.81 ms elevated and 178.57 ms at shoulder height. The west bank read 429.42 ms and 474.69 ms. Two more shoulder samples after turning back to the same view read 87.24 and 68.44 ms. Frame readback sometimes took over a minute. These isolated readings include capture overhead and cannot establish the shader cost or performance parity. Both builds logged the same four Metal compute kernel errors. The driver, logs and raw captures including the extra frames are in `/Volumes/Extreme SSD/OpenLegend-art/2026-12-19-main-detail/Walk.tar`, verified against the adjacent `Walk.sha256`.

## Wayside hearth

The [hearth workflow](../../../docs/production-workflows/unreal/landscapes.md#lay-out-the-walk) uses original geometry, procedural materials and a local light. Keep gaps between the moving flames so the logs remain visible at shoulder height. The stone ring is wider than the interaction target. Aim at its centre. The art adds no collision and gives no indication of how many branches remain.

In `~/Documents/ChatGPT/OpenLegend-art/2026-12-19-main-hearth/`, open `study/Compare.html` or run `Play Main.command` with local PostgreSQL running. The launcher uses port 3248 and a separate Main save with live AI disabled. The player gathered branches and reed fibres and added four branches through ordinary actions. Sign in, rotate left, right-click the centre of the ring and choose **Light Wayside hearth**. Use X for shoulder view and the clock arrows to preview night. Fuel keeps burning during the preview. Fresh Main starts with cold, empty hearths.

The packaged Mac comparison uses `9344e37c2` and `2d8f6b177` with the [same private inputs](#restoring-the-private-inputs), UE 5.9.0 CL 61469031, Metal SM5, Epic quality, Detailed shadows and 1920 × 1080 at 100%. Both started from copies of the same save. The clocks showed 14:25 and 14:27, then 21:25 and 21:27. The player lit the fire, paused, enabled reduced motion, put it out with fuel remaining, relit it and walked around it until the fuel ran out. Pause held fuel and flame steady. Reduced motion held the flame while fuel burned. Both ways of extinguishing left cold wood and stone. Bright flame tips can still look like ribbons. No sound, live AI or combat was assessed.

On the 32 GB M1 Pro, afternoon frame times before and after were 108 and 136 ms elevated, 161 and 207 ms at shoulder height. Night readings were 69 and 74 ms elevated, 74 and 76 ms at shoulder height. Single readings with offscreen capture and a 15 fps cap cannot isolate the cost of the fire. Both runs logged the same four Metal compute errors. The final import matched the 26 baseline warnings, the cook was clean and all 66 package files and the app signature verified. Raw recordings, logs and the first fire iteration are in `/Volumes/Extreme SSD/OpenLegend-art/2026-12-19-main-hearth/Walk.tar`, verified against `Walk.sha256`.
