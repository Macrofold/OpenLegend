# Production-ready art packages

Use this procedure when the requested finish is **production**, or when **integration**
requires new or changed assets, except model and animation prototypes, which use the
[short prototype path](README.md#prototype-path). Read the common steps and only the matching
asset recipes for the requested scope. A study alone still stops at the
[study boundary](README.md#2-request-settings). Props, characters and creatures follow
[3D models](3d-models.md), which applies these package rules.

The result is a usable package for a named consumer, with retained sources and a repeatable
export route where finishing is needed. Confirm current importer support before promising
game-ready files; label a package for a proposed consumer accordingly. Installing assets,
changing game code and qualifying the running game remain integration.

Apply the requested [quality](README.md#quality-the-simple-and-full-paths). Prototype quality keeps
the requested format and applicable consumer requirements while limiting finishing and coverage
to the stated use; a usable export need not be a polished or reusable character family.

Reuse compatible assets without reconstructing unavailable upstream authoring projects.
Retain available original inputs and working sources for delivered assets. Require particular
editable masters only when the agreed deliverable or revision depends on them. Record editing
limits. A generated image may itself be the source; a prompt is not a substitute for its bytes.

## Polish or finalize a selected model

“Polish/finalize this model” selects `quality=finished`, the selected `resume` source, and
export-only delivery unless integration was requested. Keep its existing rig, clip coverage and
adequate materials unless the intended final use requires a change.

1. Reopen the exact prototype and its available editable source, rig, clips and materials. Resolve
   the target from the current selection or supplied reference; do not start a new concept study.
2. Inspect gaps against the intended consumer and finish. Preserve approved identity and working
   components. Identify only needed shape, topology, material, skin/contact or motion repairs;
   missing source editability is a concrete repair constraint, not permission to replace the identity.
   Check that the selected source is still approved to continue; an older selection does not reverse a
   later rejection or bypass the [people design](../../maintainers/art/people.md).
3. Apply the matching recipes below, or the [3D models](3d-models.md) steps for a model, to those
   gaps, then export and recheck affected dependencies using the [repair map](../assets-and-animation.md#repair-map-and-downstream-effects).
   Reuse still-valid evidence and preserve the delivered source/output through the shared handoff.
   Do not regenerate the whole model, add unrequested clips, or expand one asset into a reusable
   family merely because finishing was requested. Integration, when requested, uses its existing owner.

## 1. Define the package before finishing

Start from the task brief and any selected source revisions. Reuse established direction
and usable parts. In the [owning study record](study-record.md), list
the requested assets and their required parts, views, states, clips or variants. Mark which
already exist, need finishing, or are blocked. A focused revision updates its affected
exports and dependencies; it does not recreate an unrelated family.

Identify the consuming component, renderer/importer, rig or audio system and its current
contract. Read the relevant [production chapter](../README.md) and technical owner. Reference
settled requirements instead of copying them. Resolve only missing applicable fields:

| Contract                    | Record for this package                                                                                                                        |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Representation and coverage | What is native drawing/layout, image, sprite, model, rig, clip, material, scene, effect or audio; exact required members and dependencies.     |
| Format and compatibility    | Supported source/export formats, importer and relevant tool versions, required channels/features, rig or component conventions.                |
| Dimensions and coordinates  | Intended display sizes and densities, source dimensions, units, orientation, pivots, origins, attachment points and safe regions.              |
| Playback and state          | State/view/clip names, timing, loops, transitions, root-motion convention and presentation markers where needed.                               |
| Rendering and resources     | Color space, alpha handling, filtering, texture/channel conventions, compression and existing size/resource budgets relevant to this consumer. |
| Identity and rights         | Existing asset IDs, source revisions, required attribution, permitted uses and visibility; distinguish usable sources from reference-only art. |
| Inspection                  | Which delivered files and representative conditions will prove the requested coverage, and what requires later game integration.               |

Choose routine export settings from the existing consumer and record them. Do not impose
one resolution, polygon count, frame rate, codec, rig or filename schema on all art.
If there is no established naming convention, use stable descriptive filenames containing
the asset, role and necessary variant; preserve original names in provenance and map
exports to existing asset IDs. File names are not immutable revision identities.

For raster output, derive pixel dimensions from intended display size and supported display
density/quality tiers; inspect the largest and smallest intended use. Deliver multiple
densities only when the consumer needs them. Keep a suitable editable master and generate
exports from it. Vector export is appropriate for supported vector artwork, not a promise
that tracing a textured image will preserve its quality.

If a missing consumer requirement would change the representation or invalidate the package,
resolve that dependency before the affected work. Continue independent preparation; do not
invent runtime support, silently change scope, or implement a new importer to finish an
export request.

## 2. Choose a finishing method and prove one complete asset

Inspect original files, layers, geometry, rigs and available exports. Select the least
destructive method that can actually meet the contract:

- Reuse a compatible source and export it with the required settings.
- Extract and clean existing separable parts when their underlying pixels or geometry exist.
- Rebuild exact repeated structure in a vector, layout, modeling or procedural authoring tool.
- Generate or paint missing parts against the selected reference, then finish and inspect them.
- Retopologize, unwrap, rig, skin, retarget or bake when the required model/motion representation
  cannot be obtained from the current source.

Use authorized tools and their current skills; these alternatives do not override host tool
requirements. Record which parts were reconstructed. Flattened concepts do not contain
recoverable hidden layers, and an attractive render or movie does not supply geometry or rig
clips. A provider's “layers,” “transparent” or “game-ready” label is not export evidence.

Take one representative asset through source cleanup, final export and inspection before a
large batch. Choose a sample that exercises the difficult construction, deformation, resize
or playback requirement. Reuse a valid earlier proof when its dependencies are unchanged.
Fix the recipe at its source, then apply it to the requested set. Additional creative
variants are needed only when requested or necessary to resolve a real design question.

## 3. Finish the relevant asset types

Use the applicable recipes and skip steps already satisfied by the selected asset.
Finalize changed geometry, rigs, textures and other inputs before qualifying their dependent
final exports. Preliminary assembly,
lighting and motion previews may proceed with clearly identified unfinished inputs.
Independent pieces can proceed in parallel under the [shared working-file rules](README.md#7-working-files-ids-and-records).

| Deliverable                                                  | Finishing recipe                                                  |
| ------------------------------------------------------------ | ----------------------------------------------------------------- |
| UI surfaces, frames, decorative controls or a UI artwork kit | [UI artwork](#ui-artwork)                                         |
| Icons, portraits, illustrations or static backgrounds        | [Static 2D artwork](#static-2d-artwork)                           |
| Directional sprites or frame animation                       | [Sprites and frame animation](#sprites-and-frame-animation)       |
| Deformable or articulated 2D characters                      | [2D rigs](#2d-rigs)                                               |
| Props, items, equipment or modular rigid geometry            | [3D models](3d-models.md) (rigid route)                           |
| Rigged people, creatures, clothing or body families          | [3D models](3d-models.md) (character and creature routes)         |
| Skeletal or other rig-based motion                           | [Animation clips](#animation-clips)                               |
| Textures, decals or reusable surface recipes                 | [Materials and textures](#materials-and-textures)                 |
| Environment kits, assembled places or lighting setups        | [Environment and scene packages](#environment-and-scene-packages) |
| Particles or other visual effects                            | [Visual effects](#visual-effects)                                 |
| Sound effects, ambience, music or recorded speech            | [Audio](#audio)                                                   |

### UI artwork

1. **Decompose by use.** Separate reusable decoration from live content and native
   layout/drawing. Identify pieces that remain fixed, resize, repeat, crop or move
   independently. Keep typography, counters and interactive state in their appropriate
   editable/native owners; do not bake live content into decoration.
2. **Construct the parts.** Recover usable layers or rebuild clean sources. For a resizable
   frame, choose supported slicing, separate pieces or vector construction; not every
   element needs nine-slicing. Make repeated edges/fills seamless and independently placed
   ornaments complete. Remove baked backgrounds and repair edge fringes without losing
   intended translucency. Under `exact` or `faithful` fidelity, keep the source's own pixels:
   make resizing parts repeat real textured spans rather than averaged or flattened strips,
   and measure glass, colour and texture against the study's own surfaces.
3. **Specify assembly.** Record source dimensions, slice boundaries where used, repeat versus
   stretch behavior, scale, anchor/pivot positions, overlaps, minimum valid sizes and content
   insets. Declare source-pixel versus layout-unit measurements. Preserve consistent texture
   and stroke scale across the family.
4. **Export real pieces.** Deliver each required reusable part or supported frame sheet with
   its assembly metadata, actual alpha where needed and the selected density variants.
   Retain the sources used and composition specifications; a labeled sheet of examples is
   a preview, not the individual exports.
5. **Assemble and inspect.** Use the existing component specimen or a disposable preview
   reading the final exports and declared measurements. Check minimum, wide and tall sizes
   for resizable elements, and declared sizes/scales for fixed artwork. Exercise intended
   display densities, bright/dark busy backgrounds and required states. Inspect
   seams, distortion, clipping, text-safe regions and transparent edges. Keep the preview
   recipe and observed limits. Actual focus, hit testing and responsive game behavior follow
   [interface integration](../scenes-and-interfaces.md#art-directed-working-interfaces).

### Static 2D artwork

For construction rather than only finish, the optional [illustration reference](../../../art-direction/research/ai-asset-prompting/illustration-and-process.md) covers proportions, value layers, material-specific marks, readable maps/banners and the difference between making and revealing artwork.

1. Establish each asset's actual use, framing, aspect ratio, view/lighting, padding and
   identity anchors. For backgrounds, define safe regions and permitted crop behavior.
2. Separate requested items into usable files. Clean edges and unwanted backgrounds,
   reconstruct missing content only where needed, and preserve intended transparency.
   Normalize family scale and framing without erasing distinguishing features.
3. Export at the declared dimensions and supported formats from the retained working source.
   Produce only required crops, states and density variants; retain layered compositions
   when layers are needed for later editing.
4. Inspect the exported files at normal and smallest intended sizes and against their
   expected surroundings. Check recognition, cropping, alpha halos, compression damage and
   family consistency. Deliver individual artwork, masters and the dimensions/crop contract.

### Sprites and frame animation

1. Enumerate required directions, actions and states from the consumer; keep them distinct
   from decorative alternatives. Confirm the accepted camera behavior rather than restricting
   it to accommodate an incomplete sprite set.
2. Produce frames with consistent identity, lighting, apparent scale, registration and
   contact points. Repair unintended jitter, changing details and missing poses.
3. Assign frame order and duration, loops or one-shot endings, pivots and relevant presentation
   markers. Test contact and start/end poses before packing.
4. Export individual frames or the consumer's supported atlas. For an atlas, record frame
   rectangles, padding/extrusion, original sizes, trim offsets and pivots; check filtering
   and mip behavior where used. Keep authored frame sources and supplied unpacked originals.
5. Play the exact delivered sequence at normal speed and inspect frame stepping, loop seams,
   direction changes and required transitions. Deliver animation metadata with the images;
   a contact sheet or preview video does not replace either.

### 2D rigs

1. Confirm the supported rig format, hierarchy, deformation features and draw-order rules.
   Select or build a compatible rig before generating a family of dependent animations.
2. Separate drawable parts with sufficient concealed overlap for movement; author pivots,
   meshes/deformation, constraints and attachment points in an editable source.
3. Fit the artwork and weights, checking extreme intended poses, joint gaps, clipping,
   draw order and attached items. Correct the source rather than hiding a broken joint in
   one pose.
4. Export rig, artwork and requested clips together using the consumer's supported features.
   Reopen the export in a compatible player and check deformation and animation playback.
   Supply rig/version dependencies, part names, attachment conventions and sources. A layered
   character image alone is not a usable rig.

### 3D props, characters and creatures

[3D models](3d-models.md) owns these recipes step by step: reference views, generation or
library fitting, candidate checks, Blender cleanup, rigging, clips, export and in-game
review. Apply its consumer contract and budgets together with the package rules on this page.

### Animation clips

Use [Animation authoring](animation.md) for reuse, the conditional new-human-motion default, source
adaptation and retained-clip assembly. It preserves the selected model and rig and distinguishes
current commands from the planned adapter/qualification. These finishing checks apply to the
actual target clip regardless of source; `motion=polished` does not imply regenerating suitable clips.

The optional [motion reference](../../../art-direction/research/ai-asset-prompting/motion-and-visible-work.md) preserves practical phase, contact, grip, cloth and mechanism methods. Use it for the specific defect or action; a polished video does not replace the clip/package requirements below.

1. Pin the actual rig/source revision and requested actions. Define clip identity, duration,
   time units, loop behavior, start/end poses, supported blending and root-motion convention.
   Art follows native movement/action timing; it does not become a second gameplay authority.
2. Block and review the intended poses/contact at gameplay scale before polishing motion.
   Author, capture or retarget onto that rig. Resolve rest-pose/proportion differences,
   then repair foot sliding, hand/grip contact, joint limits and unintended root drift.
3. Review required loops, transitions, interruption/recovery poses and attachments. Include
   presentation markers only as supported metadata tied to existing action semantics.
4. Bake/export supported channels with the required sampling and compression. Retain the
   source motion and any retarget/bake settings needed to reproduce the export.
5. Load the exported clips on the exported rig and check normal-speed motion plus critical
   contact frames, seams and transitions. Record clip coverage and dependencies. Generated
   video may be motion reference; it is not a substitute for playable rig data. Integration
   follows the [animation route](../assets-and-animation.md).

### Materials and textures

1. **Plan Unreal Master Materials, UV panels, and resolution before painting or baking.** Pin the intended surface, physical texture scale, tiling axes, and Unreal shading model; read lighting rules from the look's [production notes](../../../art-direction/decisions.md#how-the-current-look-changes-production).
   - **Shared Unreal Master Material, Substrate & Tiling Detail Normal architecture:** Author hero assets to feed shared Unreal **Master Materials** or **UE5 Substrate / Material Layers** (`MM_CharacterSkin`, `MM_Eye`, `MM_Cloth`, `MM_Leather`, `MM_Metal`, `MM_Chainmail`, wood, stone) via Material Instances rather than one-off shaders—never forcing distinct physical surfaces (such as wool, leather, chainmail, and forged steel) through a single shader and one global Detail Normal. Macro folds, seams, wear, and color variation live in the asset's unique **`2048×2048`** map (up to `4096×4096` where justified for hero faces/bodies), while fine fabric weave, leather grain, wood grain, and brushed-metal micro-roughness come from per-material **tiling Detail Normal and Detail Roughness maps** blended inside the Master Material, optionally parameterized by an **RGB Material / Wear / Dye / Wetness Mask** for runtime dye palettes and dynamic environmental dirt/wetness without per-asset 8K texture bloat.
   - **Native Unreal shading models (`UE 5.8` Substrate default):** Use **Subsurface Profile / Substrate SSS** (`MM_CharacterSkin`) for human skin—keeping physiological dielectric **`Specular = 0.50`** (`F0 ≈ 0.035–0.04`) with natural dual-lobe specular sheen (broad base roughness paired with a subtle tighter sebum lobe, matched across Head and Body Material Instances—never clamping base roughness into a dry `[0.48+, 0.88]` chalk/stone floor, never dropping specular toward zero into wax, and never dropping body roughness below head roughness into oiled plastic), physiological Burley SSS across both face and body (`SkinMasks.B ~0.18–0.30` on torso/limbs vs. thin ear/nostril scatter up to `1.0`, never crushing body SSS near zero into dry stone), balanced anatomical sulcus **`Cavity`** (`~[0.52, 1.0]`, neither bleached flat to `1.0` nor over-darkened into carved stone grooves), subtle cellular/physiological micro-pore **Detail Normals** (never tiling isotropic Gaussian white noise, which reads as sandstone grit), preserved steep muscle-striation normals (masking only `nrm.z < 0.35` missed rays inside narrow pressed-web masks, never globally clamping steep slopes), and natural warm/cool physiological skin chromaticity variation (`0` uniform single-RGB lock). Use **Cloth / Fuzz** for wool, velvet, and brushed linen sheen, **single-lobe natural satin roughness (`0` low-roughness plastic clear-coat overlay; `0` heavy post-bake contrast/AO crushing)** for `MM_Leather`, **isotropic forged/brushed `MM_Metal` (`Anisotropy = 0.0` by default**, enabling directional tangent anisotropy only when UVs are explicitly aligned to brush direction so rotated UV charts never shear highlights across seams), **opacity-masked / Parallax Occlusion Mapping (POM)** + anisotropic tiling normals for chainmail over padded backing, the dedicated **Eye** shader for corneal refraction over a recessed iris, and **Groom** (strands) or **Anisotropic Hair** shaders for hair and beards. For modular Chaos Cloth garments, enable **Used with Clothing** on the Master Material so materials never drop during simulation or LOD switches.
   - **Guaranteed contiguous `≤ 30–48`-chart UV panels, split-normal cleanup, hard-edge = UV-seam rule, and `MikkTSpace` tangents:** Clear imported custom split normals (`customdata_custom_splitnormals_clear()`) on imported donors and runtime meshes, never cut UV seams with fragile coordinate-plane checks on individual edges, and **never ship `Smart UV Project` or `1,000+`-island decimated AI confetti** (which flips `MikkTSpace` tangents across triangle edges into a faceted checkerboard under Unreal's tiled `DetailNormal`, even when Blender Cycles looks smooth). Derive panel membership from persistent topological vertex metadata, assign each face to `≤ 30–48` clean contiguous flat tailoring or armor charts per piece, mark **every** edge between two panels **and every sharp/hard bevel edge** as a UV seam, unwrap circumferential rows by true 3D arc-length with consistent right-handed UV winding (`+Z → +V` upright grain), and isolate distinct material trims (collars, plackets, cuffs, rolled leather bindings, metal plates) onto **dedicated Material Slots, straight `U`/`V` quad strips, or antialiased `2048²` RGB Material Masks** separated from base cloth panels so normal gradients and ORM roughness never bleed across material borders—never rasterizing straight borders or stitching by thresholding coarse interpolated 3D vertex positions in pixel space, and never merging separate equipment pieces onto one downsampled shared atlas. Verify **`0` overlapping islands, proportion-preserving packing fill (`≥ 70%` on flat 2D tailoring panels or maximum distortion-free fill on curved 3D shells—never non-uniformly stretching curved charts into rectangles to inflate fill), and bounded UV stretch distortion** numerically **after** joining all 3D hardware, straps, liners, and lip returns onto the final mesh before baking, and export exact **`MikkTSpace` tangents** (`use_tspace=True` on FBX) so smooth curves and high-specular steel stay free of `BC5` shading seams under Lumen. Pad island borders by `8–16 px` (`2K`) matching bilinear dilation margins so mipmaps never bleed gutter streaks across islands. Keep asymmetric marks unmirrored and maintain consistent world-space texel density across hero surfaces.
2. **Isolate bake donors, bake once via direct-socket `EMIT` before deformation, and calibrate color objectively.**
   - **Native-space outer-only donor baking:** Clear imported custom split normals and apply a tight UV-preserving weld with smooth shading on high-resolution 3D donors, strip interior cavity walls, interior facing/yoke loops, and fused underlayers, and bake **`BaseColor`, `Roughness`, and `Metallic` once directly from the highest-resolution source sculpt and `4K` maps via direct-socket Cycles `EMIT` bakes** (wiring each donor Principled BSDF socket directly into `ShaderNodeEmission`, which transfers exact linear/albedo values on both fabrics and metals without Cycles `DIFFUSE` blacking out `Metallic > 0` surfaces—never resampling an already-baked low-poly `2K` map onto repacked UVs or flattening expressive texture detail, tonal variation, and roughness breakup with flat procedural colors), plus `MikkTSpace` Cycles `NORMAL` and `AO` **in native donor space while runtime and donor surfaces overlap (`0 mm` offset)**—before pose or fit deformation, keeping low-poly fold relief unchanged after tangent-space normal baking. Convert linear float bake buffers to `sRGB` before color calibration, clamp ambient-occlusion floors (`≥ 0.55–0.60`, with zero patchy Voronoi ORM noise) so tight creases do not bake black soot, never globally box-blur baked normal maps across UV islands, and heal masked generator scars across **`AO` as well as `BaseColor` and `NORMAL`** via period-matched patch cloning or valid-neighbor dilation.
   - **Tactile detail, material masks, and dynamic dye/wetness bounds:** Remove unintended baked studio highlights from `BaseColor` without washing out expressive texture detail, tonal variation, or hardware masks, convert linear vs. `sRGB` color presets accurately for both Blender Principled BSDF inputs and Unreal `LinearColor` Material Instance parameters (never entering raw `sRGB` triples into linear color inputs, which washes dark leather and metal pale or shifts dye tints pastel), author crisp fine dashed valley and edge topstitching rather than blurred dark grid lines, keep matte organic materials (`cloth`, `leather`, `wood`) at `metallic = 0.0` independently of metal hardware (`clasps`, `buckles`, `rivets`), and clamp dynamic **wetness** darkening floors (`≥ 0.55×` base albedo on cloth and leather so folds never crush to solid black; `Roughness ≥ 0.18–0.22` on wet metal so armor never turns into mirror chrome). Author seamless periodic macro detail tiles (`50%`-shifted cosine toroidal crossfade, never kaleidoscope mirror-tiling) cropped strictly inside pure unobstructed swatch interiors of flat-lit macro references for Unreal's Master Material detail slots, and separate multi-material surfaces along clean topological seam loops, dedicated submeshes, or smooth pixel-level **RGB Material Masks** (`16 px` `EXTEND` gutter dilation)—never jagged per-triangle RGB/luminance thresholding across low-poly faces.
   - **Verify maps and swatches:** Measure median rendered `sRGB` swatches on primary surfaces directly against the approved in-context reference under the same lighting, and visually inspect exported maps directly to confirm clean UV packing and crisp detail.
3. **Export Unreal-ready textures and channel packing:** Cook source PNG/TGA/EXR inputs through Unreal Interchange into **`BC7`** for `BaseColor` (`sRGB`) and packed linear **`ORM`** (`R` = Ambient Occlusion, `G` = Roughness, `B` = Metallic), and **`BC5`** (2-channel high-precision normal compression) for **Normal Maps** using DirectX `-Y` green polarity (or enable `Flip Green Channel` on OpenGL-baked normals in Unreal). Leverage **Texture Streaming / Virtual Textures** for runtime VRAM residency rather than downscaling hero sources to tiny browser textures. Preserve graph inputs and Material Instance parameters; a swatch alone does not reproduce a material.
4. Repair repeated boundaries and test a multi-tile assembly where repetition is required. For decals/atlases, define coverage, edge behavior, and padding.
5. Inspect the final Material Instance inside **Unreal Engine 5** on the target geometry under **both Lumen look-dev lighting (midday sun, shade, and warm local firelight) and the active `apps/unreal` economical client renderer profile** at both play distance and permitted close inspection. Verify seams, `MikkTSpace` tangent continuity, normal polarity, roughness/fuzz/anisotropic response, scale, mip stability, and `BC7`/`BC5` compression cleanliness. Deliver maps, material assignments, and recipe/settings through [scene/material production](../scenes-and-interfaces.md#places-materials-and-lighting).

### Environment and scene packages

1. Choose the requested representation: modular kit, Nanite prop/foliage family, PCG placement rule, assembled level, or lighting setup. Reuse the corresponding image/model/material recipes instead of rebuilding every place as a monolithic scene.
2. Establish common scale, orientation, pivots, join/grid rules where applicable, and boundaries between modules. Author static architecture, rocks, and hero environmental props as **Nanite**-ready manifold meshes with clean silhouettes, keeping a conventional LOD/foliage fallback for masked leaves and lower desktop quality tiers. Keep **PCG** placement graphs, seeds, **World Partition** boundaries, and lighting inputs editable.
3. Assemble a representative portion in **Unreal Engine 5** using real imported pieces. Check joins, silhouettes, paths, object/human scale, **Lumen** bounce light/interiors, camera views, and moving-view stability. Authoritative terrain, collision, navigation, and visibility remain with their existing server owners.
4. Export and package only the requested kit/layout/lighting data and its exact dependencies, checking that instancing, Nanite flags, foliage wind/alpha, material assignments, and dynamic lighting survive cooking.
5. Reopen the assembled package in Unreal and verify missing dependencies, joins, daylight/dusk/night/firelight conditions, and target hardware frame time (`Unreal Insights`). Follow [places and lighting](../scenes-and-interfaces.md#places-materials-and-lighting) for subsequent game integration.

### Visual effects

1. Define the effect's presentation purpose, trigger, attachment/coordinate space, duration, start/stop behavior, and **Unreal Niagara** / shader rendering method from the consuming system.
2. Author reusable **Niagara** emitters, meshes, flipbooks, or materials with exposed parameters only where useful. Create and finish their dependencies through the relevant recipes.
3. Set bounds, sorting/blending, timing, looping, interruption, scalability tiers (desktop high vs. modest laptop/Apple Silicon), and cleanup behavior.
4. Export and preserve the reusable Niagara/material setup, dependencies, and parameter/binding instructions; a demonstration movie alone does not provide an effect.
5. Exercise the final setup starting, repeating, moving with attachments, stopping, and finishing in **Unreal Engine 5**. Check readability, clipping, transparency, overdraw, and frame cost under representative overlap. Runtime event wiring, cancellation, resource lifetime, and gameplay truth remain [feedback integration](../audio-and-feedback.md).

### Audio

1. Define the requested sound, ambience, music or speech role, actual playback system,
   duration, mono/stereo/spatial use, loop/tail behavior and required variations or stems.
   Confirm voice/source rights and the permitted content before production.
2. Edit clean masters: remove unwanted layers/noise and accidental silence, repair clicks,
   retain intentional transients/tails and match the intended family balance.
3. Build exact loop boundaries, cue markers or aligned stems when required. Listen across
   repeats and transitions; export trimmed playback files separately from useful source masters.
4. Export supported codecs, sample rates, bit depths and channel layouts. Record duration,
   loop units/positions, gain guidance and stem/variation relationships; measure clipping
   and any existing loudness/peak targets rather than imposing one target on every sound.
5. Play the actual exports in the compatible playback context, checking codec loop behavior,
   tails, intelligibility and overlap at representative levels. Deliver masters, playback
   files and metadata. Follow [audio and feedback](../audio-and-feedback.md) for integration;
   a sound's presence does not grant hearing evidence or implement an optional speech system.

For an unlisted asset type, use the [custom profile](profiles.md#custom): define its actual
consumer, source/editability needs, conversion steps, required exports and inspection conditions.
Reuse the nearest recipes and add only the missing type-specific requirements.

## 4. Validate the exported package

Validate the final consumer files after all packing, compression and conversion, not merely
the source viewport. Use an existing importer, viewer, component specimen or playback tool
with compatible settings. Reuse current tooling; create only a disposable preview if needed,
not a new maintained validation service.

Check inventory coverage and dependency resolution, then the recipe's visual/technical
conditions. Inspect applicable dimensions, units, alpha, channels, clips, bounds, file sizes
and resource budgets from the actual files. Check each export for completeness and use
representative assembled cases for behavior that spans a family. A source change invalidates
only its affected exports/evidence; rebuild and inspect those dependents before packaging.

For a supplied or selected source, build the [matched-scale comparison](README.md#matched-scale-comparison)
from the final exports drawn as their consumer draws them, and list every remaining visible
difference before reporting fidelity.

Preserve useful previews and the exact settings or recipe needed to reproduce inspection.
Record the inspected export revision, tool/consumer, conditions, outcomes and concrete gaps
in the study record. Apply the [independent critique](README.md#independent-critique)
to substantial packages. A viewer check establishes the demonstrated conditions, not game
performance, gameplay correctness or broad device qualification. An unavailable required
check stays unverified; do not label its dependent deliverable production-ready.

## 5. Package, preserve and hand off

Use the existing asset catalog/manifest and storage workflow; the study record links those
records rather than creating a competing schema. Separate retained sources, consumer exports
and inspection material in the external workspace so a delivery package includes only its
needed files. Use the existing layout where one is established.

A complete package contains, as applicable:

- **Sources:** available original inputs, working sources for delivered assets and required
  licensed dependencies; label reconstructed sources and unavailable upstream files.
- **Consumer exports:** every requested member with its exact dependencies and required
  assembly/playback metadata. No missing texture, font, rig or clip is hidden behind a preview.
- **Export instructions:** retained input-to-export mapping and, for transformations performed,
  relevant tool versions, settings/presets and commands or authoring steps. Reusing an unchanged
  asset requires its exact source reference, not a new recipe or identical regeneration.
- **Inventory and provenance:** logical asset/part IDs mapped to exact exports, dimensions or
  units, compatibility data, source revisions, rights/attribution and current completion state.
  Use current manifest fields for hashes, byte lengths, media types and dependencies.
- **Inspection and handoff:** representative previews, checked conditions/results and limits,
  loading/assembly instructions, and specific remaining integration or approval dependencies.

Publish through [preserve and resume](README.md#9-preserve-and-resume) and
[Working with game assets](../../asset-workflow.md); retrieve and verify the exact package
and dependencies before marking it archived. Keep all payloads, including editable sources,
SVGs, model/animation data and preview bundles, outside Git. Public study/source access and
runtime selection retain their separate permissions.

Report readiness precisely: **exported**, **technically checked for the named consumer**,
**archived**, **selected**, and **integrated** are separate facts. Production is complete
when requested exports, agreed source/editability requirements, applicable checks and preservation
are complete, with any later integration work explicitly identified. A partial package may
be preserved and handed off as partial; recording its gaps does not complete it.

If integration was also requested and its dependencies are resolved, continue through the
existing component, renderer, animation or audio owners and normal verification. Otherwise
deliver the exact package references and the commit-pinned study record without changing
the game's selected assets.
