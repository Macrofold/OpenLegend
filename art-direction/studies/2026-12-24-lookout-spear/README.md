# Lookout spear concepts (2026-12-24)

## State

Stage 2, explore. Three concepts created and inspected; **none selected**. Not archived to S3 (the AWS sign-in had expired), not modelled, not in the game.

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

## Interpretations and defects to fix after a pick

- **c01:** the cross-pin shows in both the face and edge views, though one pin can only show in one. The socket's rolled seam is missing. The head is about 36 cm with its socket against 24 cm asked; that matches the Met spear, so size needs a decision. The foot ring sits at the end in one view and above it in the other.
- **c02:** the point became a wide, blunt leaf blade instead of the plain long taper requested. The first rawhide wrap sits beside the head in the close view but well behind it in the full view.
- **c03:** about 21 cm of flint shows against 13 cm asked, long and fragile for real use. The split in the pole appears in both face and edge views. The pole bends slightly near the foot.

## Recommendation

Agent-recommended, not owner-selected: **c01**. The spear is found rather than crafted, so an iron head sets it apart from the stone, wood and cord tools made at camp. Its simple symmetrical head also suits the [straight-axis build route](../../../docs/production-workflows/art-flows/3d-props-and-objects.md#2-weapons-tools-and-handheld-equipment). Choosing it would call for a small item-description change, since "a long wooden spear" omits the iron head.

## Cost

Balance 1,713.75 → 1,707.25 Higgsfield credits: 6.5 credits, about $0.25–0.32 at the Plus plan's value. Two GPT Image 2.5 jobs were refused by Higgsfield's content filter with status `nsfw` and refunded: the first c01 wording, and c03 after plainer wording ("pole", "foot end") had cleared c01 and c02. c03 then used the second image model named in [Tools](../../../docs/production-workflows/art-flows/tools.md#higgsfield).

## Resume

- **Working files:** `OpenLegend-art/2026-12-24-lookout-spear/study/` on Mike's external drive `Extreme SSD 1`, holding `concepts/` (images, prompts, job records, refused attempts) and `review/` (sheet and its script).
- **Before archiving:** Mike signs in with `aws login --profile openlegend --region us-east-2`, then publish to private `art-studies`.
- **Next:** Mike picks a direction. Then fix its listed defects while making the clean reference views. A finished held weapon also needs the approved body's hand for the grip check; that file was not found on this Mac.
