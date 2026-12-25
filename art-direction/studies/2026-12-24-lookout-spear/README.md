# Lookout spear (2026-12-24)

## State

Mike chose **all three** concepts (2026-12-24), then asked for all three in 3D with one paid try per head (2026-12-25). [All three models](#3d-models) are built, reviewed and exported, and await his acceptance. In the game they are three separate weapons in the [weapon set](../../../docs/worlds/base/weapons.md): the found Lookout spear uses c01, and a player can make the c02 and c03 spears. The game does not draw them yet.

## Brief

- **Purpose:** the first weapon taken through the art workflow. The spear lies in the equipment case at the abandoned lookout and is [a reward worth using](../../../docs/worlds/base/rewarding-expeditions.md#rewards-worth-using).
- **Settings:** asset profile; full path, three directions; default tools; budget $10 for the task. Stop for Mike's pick before any 3D model.
- **Look:** [current direction](../../decisions.md#current-direction-at-a-glance): cinematic realism, natural materials, real sizes, no fantasy ornament, nothing low-poly or toy-like.
- **Game facts:** the [item definition](../../../packages/domain/src/worlds/base/items.ts) says "a long wooden spear left at the lookout", rigid with a shaft and a point. It takes [both hands](../../../docs/worlds/base/shield-defense.md#compatible-equipment), thrusts, and reaches 2.2 m. No damaged or alternate state is recorded.
- **Assumption:** 2.1 m overall with a pole about 3 cm thick. The game records reach, not the object's length.
- **Builds on:** nothing rejected or provisional. No existing spear model was used.

### References

Viewed in a browser only; nothing was downloaded or uploaded to a generator.

- [Met boar spear, German, 16th century](https://www.metmuseum.org/art/collection/search/27059): 237.8 cm overall, 36.8 cm head, 8.7 cm wide. Used for the ridge, socket and rivet.
- [Excavated iron spearheads](https://commons.wikimedia.org/w/index.php?search=medieval+spearhead+iron+socket&title=Special:MediaSearch&type=image) and [boar spears](https://commons.wikimedia.org/w/index.php?search=boar+spear&title=Special:MediaSearch&type=image) on Wikimedia Commons: leaf outlines, diamond sections and rolled sockets.
- [Schöningen spears](https://en.wikipedia.org/wiki/Sch%C3%B6ningen_spears): all-wood spears 1.84–2.53 m long and 29–47 mm thick.
- [Knapped obsidian points](https://commons.wikimedia.org/w/index.php?search=obsidian+spear&title=Special:MediaSearch&type=image): overlapping flake scars and thin sections. No photograph of a bound stone head was found, so the cord-and-pitch joint in c03 rests on description alone.

## Candidates

| ID  | Direction                                                              | Generator                                     | SHA-256 of the image |
| --- | ---------------------------------------------------------------------- | --------------------------------------------- | -------------------- |
| c01 | Forged iron leaf head, socket and cross-pin; ash pole; leather handhold | GPT Image 2.5 (Flare), high, 2K, 3:2           | `533a0ee8179a721ad6e52c01b792bd7edde6fca32706135b6e048d0c3b7ffe10`              |
| c02 | One piece of wood, fire-hardened point, rawhide handholds              | GPT Image 2.5 (Flare), high, 2K, 3:2           | `dbf29414289b1d6a05224d5d367327c4b20f2ec7bd9aff7f84ca21caece3d8d3`              |
| c03 | Knapped flint set in a split pole with pitch and plant-fibre cord      | Nano Banana 2.1, 2K, 3:2, high thinking; c01 supplied for layout only | `2932e7c80ca44ce6a16a8d9482db5045bf9b29d98f222d1db7ac81cffac53a8e` |

Comparison sheet `review/explore-sheet.png`: `430dafb18e27d7040de4d68142c3bd265975c469d6c484a208686f7895c3e0ac`.

## Defects found in the concepts

- **c01:** the cross-pin showed in both the face and edge views, the socket seam was missing, and the foot ring moved between views.
- **c02:** the point was a wide, blunt leaf blade instead of a plain long taper, and one wrap changed position.
- **c03:** the flint was about 21 cm long instead of 13, the split showed from both sides, and the pole bent.

The [views below](#reference-views) correct these. Agent recommendation before the choice was c01; Mike chose all three.

## Reference views

One agent per spear, all on the coordinating model. Images are in `views/c01`, `views/c02` and `views/c03`; every attempt is kept. `review/views-sheet.png` shows them together.

| Spear | Front | Edge | Back | Handhold | Foot | Full length |
| --- | --- | --- | --- | --- | --- | --- |
| c01 iron | `v03-head-front` | `v02-head-edge` | `v02-head-back` | `v01-grip` | `v01-foot` | `v03-full` |
| c02 wood | `v03-head-front` | `v01-head-edge` | `v02-head-back` | `v01-grip` | `v03-foot` | `v02-full` |
| c03 flint | `v01-head-front` | `v03-head-edge` | `v02-head-back` | `v02-grip` | `v03-foot` | `v01-full` |

**Sizes:** 2.10 m overall, main handhold 1.10 m from the tip. c01 head 36 cm with socket; c02 tapers over 35 cm; c03 shows about 13 cm of flint, 5.4 cm wide and 1 cm thick.

**Local retouches, no model used:** c02 front and back knots, foot join and full-view knots; c03 handhold and foot wraps shortened; c01 full view rebuilt with the accepted head and leather.

**Use with care in 3D:**

- **All full-length views:** proportions only. Their wood does not match the close views.
- **c01 iron surface:** use the views for shape and take the surface from `concepts/c01.png`. Two correction rounds left a crackled, scaly skin that the concept does not have, and each further edit made it stronger. The back view's edge is also too finely chipped.
- **c01 blade:** about 2.6 cm thick at the ridge, as in the concept, which is heavy for a real spearhead.
- **c02 foot:** flakier than the wood near the point.

## 3D models

Each spear is one straight prop in metres: `+Z` toward the tip, front facing `-Y`, origin at the centre of the main handhold. Empty objects mark `GripPrimary`, `GripSecondary` (52 cm further forward) and `Tip`.

| Spear | Files in `export/` | Triangles | Length | Handhold | Texture sheets (2048 px) |
| --- | --- | --- | --- | --- | --- |
| c01 forged iron | `c01/lookout-spear-iron` | 32,608 | 2.10 m | 31.0 mm | pole and head, 3 each |
| c02 all wood | `c02/lookout-spear-wood` | 50,784 | 2.10 m | 32.4 mm | one set of 3 |
| c03 knapped flint | `c03/lookout-spear-flint` | 73,022 | 2.10 m | 33.9 mm | pole and head, 3 each |

Each has a `.glb`, an `.fbx` and a `.blend`.

**What the paid tries gave.** One Meshy multi-image job per head, four views each, 100,000 triangles, seed 11 (`models/m01-iron-head.glb`, `models/m03-flint-head.glb`, kept unchanged). Both had the right outline, straight axis and separate parts. Both were smooth: the iron had no hammer marks or rust, and the flint had no flake scars in its shape and glowing orange edges. Neither is used in the finished models. They served as a check on proportions.

**How the finished models were built instead**, at no cost:

- **Shape:** each head follows the front outline for width and the edge outline for thickness, centred on one straight axis. The flint's larger scars and the cord's turns are real geometry; finer marks are in the normal sheets.
- **Colour:** taken from the approved images. Poles and wraps are the close views unrolled round the pole; blades are projected from the front and back. The iron's worn edge follows the approved edge view.
- **Fine relief:** worked out from the shading in the same images, so it is an estimate rather than a scan.
- **Filled in:** wood between the close views repeats clean stretches of them, joined where they differ least. The flint binding uses all four approved sides. Every other wrap was only drawn from the front, so its sides and back reuse that front, shifted until the strips or cord turns meet. The iron neck takes its rust from the blade, because the front and back views mirror each other there. The iron spear's hidden pole end borrows the wood spear's end grain.

Scripts are in `work/`: `unroll.py` (shared), `pole_c02.py`, `spear_c01.py`, `spear_c03.py`, `assemble.py`, `render.py`, `axis.py` (looks down the shaft), `ends.py` (finds open ends), `verify.py` (measures an export); `check.sh` rebuilds and renders one spear.

**Unreal import:** normal maps are OpenGL (`+Y`), so flip green. The third sheet packs occlusion, roughness and metalness in red, green and blue.

**Checked on the final exports** (`verify.py`, `ends.py`, `axis.py` and the [strict prop report](../../../docs/production-workflows/art-flows/tools.md)): correct length and grip points, shaft centred on its axis to within 0.1 mm, no reversed or empty faces, no open ends, and both file types inside the prop limits. Every side was compared with its approved view at matched scale, in colour and in bare clay.

**Independent review.** A fresh reviewer who had not built them compared all three with the approved views. It found no fault in the flint spear that had to be fixed. On the iron spear it rejected mirrored marks on the foot ring and a smeared point; on the wood spear, a pasted-looking foot, blurry wood beside the wraps and a visible seam in the rawhide. All are corrected in the final exports, along with the iron spear's hand stain and the flint spear's pole colour and missing knot.

**Left as they are**, visible only close up: the iron spear's socket is darker and lumpier than approved and its blade edge is duller; the wood spear's foot marks repeat round the pole and its point is mirrored left and right; the flint spear's pole streaks are slightly strong and its pitch is smooth.

**Not checked:**

- **In a hand.** The [grip check](../../../docs/production-workflows/art-flows/3d-props-and-objects.md#part-by-part-cold-visual-review-checklist-weapons--held-tools) needs the approved body. It is not on this Mac or its drives, and its upload was prepared but never published, so there was nothing to download.
- **In Unreal.** No import or lighting check yet.

## Cost

Balance 1,713.75 → 1,552.75 Higgsfield credits: **161 credits, about $6.30–7.90** at the Plus plan's value, inside the $10 task budget. Concepts cost 6.5; views cost 35 for c01, 28 for c02 and 31.5 for c03; the two paid heads cost 30 each. Refused jobs were refunded.

The content filter refused several plain descriptions with status `nsfw`. What passed on GPT Image 2.5: an honest archaeology description, a flat outline guide as the first image and a small material crop as the second. c03's concept used Nano Banana 2.1; under Mike's later [rule on art models](../../../.agents/rules/swarming/creative.md#never-use-a-lower-model-for-art), its views used GPT Image 2.5 only.

## Resume

- **Working files:** `OpenLegend-art/2026-12-24-lookout-spear/study/` on Mike's external drive `Extreme SSD 1`: `concepts/`, `views/`, `models/` (paid heads), `work/` (scripts and texture sheets), `export/` and `review/`.
- **Private archive (2026-12-25):** three `study` revisions of owner `collection/art-studies`, asset `lookout-spear-20261224`, in `art-studies` / `curated-private`. Uses are `private-study`, `source`, `offline` and `recovery`. All 529 files were downloaded again and matched the originals.
  - Concepts: revision `concepts-20261224`, operation `lookout-spear-concepts-20261224`, 22 files, 15,963,817 bytes, manifest SHA-256 `a89f78ebe57ce059a3d8914d84a99027c819b8e975110f7523602803f5bebc4c`; list in [archive-concepts.index.json](archive-concepts.index.json).
  - Views: revision `views-20261225`, operation `lookout-spear-views-20261225`, 153 files, 133,382,530 bytes, manifest SHA-256 `6f779ecedd4a10c9cc26a9db3754c546858b394ffcafd2ea57feb5e7dee95217`; list in [archive-views.index.json](archive-views.index.json).
  - Models: revision `models-20261225`, operation `lookout-spear-20261224-models-20261225`, 354 files, 502,930,095 bytes, manifest SHA-256 `d79e19c960fc2da1440ef7d6aa972b7f854bfd34cf4ade43a065fa58832aa3cf`; paid heads, scripts, texture sheets, exports and every review render; list in [archive-models.index.json](archive-models.index.json).
- **Fetch** into a new folder outside the repository: `pnpm assets workspace --index art-direction/studies/2026-12-24-lookout-spear/archive-models.index.json --all --output NEW_FOLDER`. Use another index for the concepts or views.
- **Next:** Mike accepts or corrects the three models. Then do the grip check on the Mac that holds the approved body. [WPN03–WPN05](../../../docs/maintainers/weapons.md) own acceptance, pictures and showing them in the game.
