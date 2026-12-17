# 20 · Starter assignments

[Research index](README.md) · Copy the shared brief and **one** assignment. A proposed workflow or cost cap doesn't authorize purchases, paid generation, source uploads or public release.

## Shared brief

> Work from the Open Legend checkout and read `research/aaa-cinematic-art/20-starter-assignments.md` there so the reference links resolve. Follow the repo’s AGENTS.md, [art decisions](../../art-direction/decisions.md) and [art workflow](../../docs/production-workflows/art-flows/README.md). Start from the named control. In one sentence, say what the player should notice, believe or be able to do more clearly. Confirm the actual selected asset and revision rather than trusting its display name. Preserve player scale, functional geometry, identity and what this observer can see. Start with already permitted files or manual work. Return the smallest matched visual comparison, exact source/recipe and revision, what passed, and the first blocker. Mark concept, editor and packaged evidence distinctly. Use the [study record](../../docs/production-workflows/art-flows/study-record.md) rather than creating another tracking system.

The Git checkout contains the asset selections and hashes, not the GLBs. For an offline check, use the [asset workspace procedure](../../docs/asset-workflow.md#edit-or-generate-art) to retrieve only the selected, permitted file into an external folder. The development index’s export is a comparison control, not necessarily an editable original.

For a packaged study, follow the [Unreal art handoff](../../docs/production-workflows/unreal/art.md). If the fixture or supported editing seam is missing, return the best read-only/editor evidence and name what is missing. Don't add missing game mechanics or publication infrastructure to make a proposed study pass.

## Warmer live look

Use [UE07a's north approach to Southern resting hearth](../unreal-engine-5-9-capabilities-and-workflows.md#can-an-agent-find-and-verify-a-visual-fix) in disposable Main. Match the build receipt and art index. Select the same currently permitted ring or nearby object and record the start, view angles and daylight. **The ring begins cold in a meadow**; don't assume a door, lit fire or fixed resident is present. Compare the unchanged game and one daylight tint adjustment at fixed exposure, with the same walk and Follow/Elevated views. If the fixture offers **Lock daylight**, use the same displayed time in both versions. That control does not pause gameplay; reset to the same starting snapshot so different weather or actor activity does not decide the comparison. See the [live comparison](10-live-and-retold.md#turn-the-visual-read-into-a-controlled-experiment). If there is no approved live override, propose the edit with an attributed source-only image; don't add a player preference or claim a packaged result.

## Terrain, vegetation or water

Use the [retained northwest ford and landscape](../../docs/worlds/base/first-playable-layout.md#ground-and-readable-places) and choose **one**: a slope-edge value, a decorative verge grouping, a canopy silhouette **or** bark swatch, or a bank/ripple value. Use the [exact selected canopy export](11-environments-production-cases.md#close-alternatives-for-the-first-nature-proof) for trees; change shape and texture in separate trials. At the ford keep the painted treatment and change one value or edge, without introducing animated flow. Keep physical support, access and world state fixed. Return views in both directions. Leave first scatter trials away from gameplay crops and collisions.

## Ground, floors and material family

Use [material bench examples](12-construction-and-material-cases.md#worked-examples-same-material-on-bench-and-in-gameplay), an approved source and one familiar material, such as the worn wood on the existing chest. Put an unchanged swatch next to one candidate at the same physical scale. Reverse the neutral light to expose baked shading; use warm light afterward to check the intended mood. Return normal/roughness/texture labels and one tiling/mip check at player distance. Changing a material file does not move a collision surface, change the selected footstep or assert new weather effects.

## Props, signs and everyday objects

Start with the [Broken Watchpost cache](../../packages/domain/src/worlds/base/watchpost.ts), an item pile depicted as a closed chest. The [art selector](../../apps/client/src/props/art-study/selections.json) maps `study:chest-plank-cache` to `study:chest-carved-lid`. For the asset workspace, the exact path to select is `apps/client/src/props/art-study/source-chests/chest-carved-lid.glb`; check it against the current development lock. Compare one surface repair and show scale, pivot and floor contact in daylight. If a matching playable package is unavailable, use the precise source mesh in an offline view. Do not infer a hinged lid or carrying animation from the art. For an **offline shape exercise** instead, use the [jug's actual handle and lip reference](https://www.metmuseum.org/art/collection/search/651289) and compare a manually modeled silhouette to one alternative. Don't assume the jug is a released runtime asset.

## Buildings, interiors and construction

Use the [restricted-camp replay](../../docs/projects/editable-shelters-tech-design.md#project-resync) and [disposable fixture](../../apps/unreal/README.md#optional-local-mac-smoke-check). Start with a private overlay of the sliding gate at both endpoints and along its sweep. Check clearance against posts and joints. Keep the original Rust parts and motion; the leaf is not a swappable GLB. Use the documented comparison start `(23, 0, 18)` only with the enclosure at `(24, 0, 18)`.

If there is no approved appearance override, stop at the overlay. Only a packaged replay can establish the returned state. For an **offline interior exercise** instead, assemble one wall return, threshold and floor from permitted parts. Show both sides at one human scale; leave snapping and indoor state unqualified. Take up [additional kit checks](12-construction-and-material-cases.md) only if the fit works.

## Character, face, hair, wardrobe or armor

Use [the accepted parts procedure](../../docs/production-workflows/art-flows/people.md) to choose an authorized production body. The packaged Mara sheet model is a visual/motion control, **not** approval for a new body base or a parts wardrobe. Choose one defect (brow/drape/hairline, not several), compare neutral and warm light, and show a short turn or supported contact. For garment fit, test a supported motion and relevant body proportions; do not redo the family for one fit failure. See the [people cases](13-people-motion-production-cases.md).

## Animation and animals

For a human comparison, use the [current art recipe](../../apps/unreal/tools/current-art.json): `study:mara-travel-coat` and its published animation as a visual control. Confirm which gait the game actually plays before proposing a change to it. Compare one existing contact or transition, such as feet in a short walk and stop, without inventing a basket animation. For an animal, start with the [published woodland doe control](../../apps/unreal/tools/current-art.json) if it is still selected in the test build. An earlier [packaged replay](../../docs/maintainers/unreal-engine-5-migration.md#native-player-ui-restoration--november-26) saw one doe facing away from travel. Recheck facing before changing its walk, then capture contact and a supported start/stop at normal and close distance. Keep the original world movement and collision.

## Light, weather and VFX beyond the first look

Choose one effect. For firelight, use the [Wayside lit/extinguished control](../../docs/maintainers/unreal-engine-5-migration.md#native-player-ui-restoration--november-26), not the cold Southern ring. Change one light property; check ground and character together. In motion, preserve readable action cues and the limits of the viewer’s knowledge. If the fixture is unavailable, show a source-only sketch and name what remains untested.

For wetness, use the [earned-camp roof mat](14-light-weather-vfx-and-performance.md#existing-main-rain-reference) with one dry/wet material pair and fixed lighting. Validate the real state binding only when the package exposes it. Use the [package comparison](14-light-weather-vfx-and-performance.md#run-a-meaningful-package-comparison) before proposing a new effects or lighting system.

## Interface, sound or authored cinematics

Use [Gildmoss and perception](16-sound-interface-and-cinematics.md). Choose one object icon, placement cue, environmental sound transition, subtitle or authored shot. For an interface control, the [packaged Mac review](../../docs/maintainers/unreal-engine-5-migration.md#packaged-mac-parity-follow-up--november-27) documents **In view** opening a selected object’s inspector; confirm the current UI and compare one legibility change there. Match existing content at actual screen/room scale. Show that the cue still reads with reduced motion or without relying on color or sound where applicable. A polished still or trailer isn't game evidence.

## AI source comparison

Follow the [family table](15-ai-evidence-and-benchmarks.md#practical-tooling-choice-by-artifact), one source and one viable manual/scan/library control. For an original, unpaid offline start, use a plain jug silhouette with a real handle gap and the hand-modeled version as the control. Lock approved views and measurements before trying a generated candidate. Do the no-paid-call baseline first unless generation is separately authorized. Study/tool defaults aren't authority to send images or spend. A useful finished source keeps scale and intended parts in the receiving workflow and wins on repair/acceptance, not provider speed alone.

## Static painted recollection

Use the **center panel of the existing fictional ford concept** from the [private mock instructions](10-live-and-retold.md#one-private-legend-mock); the shared brief's scene/package steps do not apply. Present one labeled paintover next to an untouched source. Preserve the traveler's route and silhouette, omit or simplify rather than add facts. No player data, engine capture, image-provider upload, recording mechanic or gallery. Stop once a viewer recognizes the same moment but distinguishes illustration from evidence.
