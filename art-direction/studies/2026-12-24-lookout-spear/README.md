# Lookout spear concepts (2026-12-24)

## State

Mike chose to take **all three** concepts forward (2026-12-24). Corrected reference views exist for each and were inspected; he has not reviewed them yet. The images are archived privately in S3. No 3D model and nothing in the game yet.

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

## Cost

Balance 1,713.75 → 1,612.75 Higgsfield credits: **101 credits, about $3.94–4.95** at the Plus plan's value, inside the $10 task budget. Concepts cost 6.5; views cost 35 for c01, 28 for c02 and 31.5 for c03. Refused jobs were refunded.

The content filter refused several plain descriptions with status `nsfw`. What passed on GPT Image 2.5: an honest archaeology description, a flat outline guide as the first image and a small material crop as the second. c03's concept used Nano Banana 2.1; under Mike's later [rule on art models](../../../.agents/rules/swarming/creative.md#never-use-a-lower-model-for-art), its views used GPT Image 2.5 only.

## Resume

- **Working files:** `OpenLegend-art/2026-12-24-lookout-spear/study/` on Mike's external drive `Extreme SSD 1`: `concepts/`, `views/` and `review/`.
- **Private archive (2026-12-25):** two `study` revisions of owner `collection/art-studies`, asset `lookout-spear-20261224`, in `art-studies` / `curated-private`. Uses are `private-study`, `source`, `offline` and `recovery`. All 175 files were downloaded again and matched the originals.
  - Concepts: revision `concepts-20261224`, operation `lookout-spear-concepts-20261224`, 22 files, 15,963,817 bytes, manifest SHA-256 `a89f78ebe57ce059a3d8914d84a99027c819b8e975110f7523602803f5bebc4c`; list in [archive-concepts.index.json](archive-concepts.index.json).
  - Views: revision `views-20261225`, operation `lookout-spear-views-20261225`, 153 files, 133,382,530 bytes, manifest SHA-256 `6f779ecedd4a10c9cc26a9db3754c546858b394ffcafd2ea57feb5e7dee95217`; list in [archive-views.index.json](archive-views.index.json).
- **Fetch** into a new folder outside the repository: `pnpm assets workspace --index art-direction/studies/2026-12-24-lookout-spear/archive-views.index.json --all --output NEW_FOLDER`.
- **Next:** Mike reviews the views, then approves 3D work. Build each pole in Blender and use generated detail only for heads and wraps. A finished held weapon also needs the approved body's hand for the grip check; that file was not found on this Mac.
- **Open:** how three spears are used in the game, which defines only one Lookout spear. c01 and c03 need their own item text, since "a long wooden spear" fits only c02.
