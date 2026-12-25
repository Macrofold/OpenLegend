# Frontier weapons (2026-12-25)

## State

All ten weapons and the bolt are modelled, reviewed and exported. **None is accepted:** Mike has not seen them. The game already has all ten as [working weapons](../../../docs/worlds/base/weapons.md) and does not draw any of these models yet.

## Brief

- **Purpose:** artwork for ten new weapons and the crossbow's bolt in the [weapon set](../../../docs/worlds/base/weapons.md). Six belong to the early game and four to the iron stage.
- **Settings:** asset profile; one direction for each weapon, because Mike asked for finished weapons without a stop to choose; default tools; a $30 ceiling shared with the [Lookout spears](../2026-12-24-lookout-spear/README.md).
- **Look:** [current direction](../../decisions.md#current-direction-at-a-glance): cinematic realism, natural materials, true sizes, honest joints. Each weapon shows only the materials a player spends to make it.
- **Builds on:** nothing rejected or provisional. The unrolling, checking and assembly scripts come from the Lookout spears.

Mike may reject any design without affecting the game, because the server does not use the models.

## Models

Each weapon is one prop in metres: `+Z` toward the working end, front facing `-Y`, origin at the centre of the main handhold. Empty objects mark `SOCKET_GripPrimary`, `SOCKET_Tip` and, on two-handed weapons, `SOCKET_GripSecondary`. Each has a `.glb`, an `.fbx` and a `.blend` in `<weapon>/export/`, and a comparison sheet in `<weapon>/review/`. The `.glb` carries every texture; the `.fbx` links only colour and normal.

| Weapon | Files | Triangles | Length | Paid credits | Known faults, seen only close up unless stated |
| --- | --- | --- | --- | --- | --- |
| Bone dagger | `bone-dagger` | 56,030 | 28.0 cm | 14 | The marrow channel ends in a blurred, redder patch. Cord turns look angular |
| Stone hatchet | `stone-hatchet` | 58,088 | 44.0 cm | 24.5 | The lashing merges into one sheet on the blunt side and a seam runs down the blunt end, both visible at 1 m. The lower knot looks like a screw head |
| Flint-toothed club | `flint-club` | 65,974 | 78.0 cm | 24.5 | The amber edge of the teeth looks like an even painted ribbon and the wood is slightly redder than approved, both visible at 1 to 3 m. The grip cord ends without a tie. The grain beside the teeth is mirrored |
| Stone flail | `stone-flail` | 51,480 | 75.3 cm | 21 | The net stands off the stone, which gives a lumpy outline at 1 to 2 m. Cord outlines are straight-sided. The tether is one fixed shape, so it will look stiff until something moves it |
| Quarterstaff | `quarterstaff` | 32,976 | 1.90 m | 17.5 | Two dark hand-worn bands can read as stain at 1 to 3 m; the approved picture has them too. Knots are smaller and plainer than approved |
| Staff sling | `staff-sling` | 108,224 | 1.40 m | 28 | The wood is smoother and redder than approved, visible at 1 to 3 m. The cords are very even. The pouch is about a fifth shorter than approved. The release loop sits in a groove that could stop it slipping free |
| Iron short sword | `iron-short-sword` | 46,163 | 62.0 cm | 14 | Thin dark gaps beside the iron inside the grip, visible at 1 m from the side. The guard is thinner than the wood around it. The left side reuses the right-hand photograph |
| Bearded axe | `iron-axe` | 43,096 | 89.6 cm | 21 | A straight join in the wood under the head. Two dark grip bands look dipped in stain, visible at 1 to 3 m |
| Iron glaive | `iron-glaive` | 54,214 | 2.15 m | 24.5 | The sharpened edge is wider and brighter than approved and the pole is very even, both visible at 1 to 3 m |
| Crossbow | `crossbow` | 69,280 | 84.0 cm with its stirrup, 72.2 cm wide | 24.5 | The bow swells and bends unevenly and the stock's outline is wavy, where the drawing is smooth. Bow, stock and cord are nearly the same brown. All three show at 1 to 3 m. A hard-edged pale patch above the trigger slot |
| Crossbow bolt | `crossbow-bolt` | 5,550 | 34.0 cm | 10.5 | Cord turns look like flat straps. The flint's scars are mostly painted. The shaft is redder than approved |

**Unreal import:** normal maps are OpenGL (`+Y`), so flip green. The third sheet packs occlusion, roughness and metalness in red, green and blue. The staff sling, crossbow and club exceed the brief's limit of 60,000 triangles, mostly in cords and teeth, so reduce them or accept the cost when they are imported.

## How they were made

1. **Views.** GPT Image 2.5 (Flare, extra-high quality, 2K) drew the front first, guided by a flat outline at true proportions. The approved front guided the edge, back and close views. Material plates gave clean wood, cord, stone and iron.
2. **Shape.** Built from the outlines: width from the front view and thickness from the edge view, on a straight axis. No paid 3D generation was used, because the [spear heads](../2026-12-24-lookout-spear/README.md#3d-models) came back too smooth.
3. **Colour and relief.** The approved images were laid onto the shape. Fine relief is estimated from their shading.
4. **Checks.** Matched panels beside the approved view in colour and bare clay, open ends, reversed or empty faces, size, sockets and texture sizes on the re-imported files.

**Borrowed or repeated:** one fibre photograph supplies the cord on the staff sling, crossbow and bolt, and the flail's cord supplies the club's. The sling's ash also covers the bolt's rod and vanes. The sword's left side and the backs of several bindings reuse the photographed front.

**The crossbow has no approved photograph.** The content filter refused the whole weapon three times. It is built from a measured drawing and photographs of oak, yew and iron, so its design rests on the drawing alone. To load it, put the bolt's origin 17 cm forward of the extra `SOCKET_Bolt`, with the vanes sideways.

## Review

Two fresh reviewers who had built nothing compared nine of the models with their approved views, five and four each. They accepted seven with the faults above and asked for repairs to the club's teeth and the crossbow's wood. A third fresh reviewer judged those two, the quarterstaff and the staff sling after their repairs and accepted all four with the faults above. The crossbow's uneven bow and stock are the first things to fix if Mike keeps the design. Whole front, side, back and clay views of the final crossbow, staff sling and quarterstaff are in the study's `review/`.

**Not checked:** in a hand, because the approved body is not on this Mac, and in Unreal.

## Inventory pictures

`shared/pictures.py` renders every picture from the finished models in one studio, with the working end toward the lower left. A long weapon turns toward the viewer so its head stays readable at 48 pixels. `shared/pictures.json` holds each weapon's angles; its file paths are for Mike's external drive. Run both through `shared/blender_slot.sh`, which limits Blender to two jobs at a time. The fourteen finished pictures are in `pictures/`, at 512 pixels with a clear background. They stay private until Mike accepts the designs ([WPN04](../../../docs/maintainers/weapons.md)).

## Cost

Balance 1,552.75 → 1,328.75 Higgsfield credits: **224 credits, about $8.70–11.00** at the Plus plan's value, for the ten weapons and the bolt. Refused jobs were refunded.

The content filter refuses plain weapon words with status `nsfw` and refunds the job. A museum description passes, with a flat outline as the first image and a small material crop as the second.

## Resume

- **Working files:** `OpenLegend-art/2026-12-25-frontier-weapons/study/` on Mike's external drive `Extreme SSD 1`. `BRIEF.md` holds the sizes, materials and prompt rules. Each weapon folder keeps its pictures, scripts, texture sheets, `export/` and `review/`; earlier exports stay in `export-r1/`.
- **Private archive (2026-12-25):** `study` revisions of owner `collection/art-studies`, asset `frontier-weapons-20261225`, in `art-studies` / `curated-private`. Uses are `private-study`, `source`, `offline` and `recovery`. Every file was downloaded again and matched the original. Each operation is named `frontier-weapons-20261225-` plus the revision.

| Contents | Revision and file list | Files | Bytes | Manifest SHA-256 |
| --- | --- | --- | --- | --- |
| Dagger, sword, bolt | [`dagger-sword-bolt-20261225`](archive-dagger-sword-bolt.index.json) | 265 | 313,372,274 | `6365064341592fab0ce4a3f12ef2623fca1033cfa496621ac933ff412275ea97` |
| Glaive | [`glaive-20261225`](archive-glaive.index.json) | 126 | 624,693,457 | `fa2ae7cf85757cedad6671cfd5119204ae570ff7bd119a257b2db82ff75c1ebe` |
| Hatchet, axe | [`hatchet-axe-20261225`](archive-hatchet-axe.index.json) | 314 | 441,487,118 | `06ba195d7f1af6e3ebaf5608b60209a0e9137f7a0877ec63ab0f2d5627e3ecb9` |
| Flail, quarterstaff, staff sling | [`flail-staff-sling-20261225`](archive-flail-staff-sling.index.json) | 414 | 1,241,237,789 | `b89707ef75481e174b85cd9ad32b8aabd1fd7a0247f8a5955e5d9d03356fb6a2` |
| Club | [`club-20261225`](archive-club.index.json) | 206 | 386,774,516 | `de95308911414bf3192445147d05383079e0930ae0f5d220fcd7a17043f60ce4` |
| Crossbow | [`crossbow-20261225`](archive-crossbow.index.json) | 184 | 478,511,437 | `98b72b05690770f485d484552ba957ce4b639fbac2ff9016fe5f4503759a0426` |
| Shared scripts, brief and pictures | [`shared-pictures-20261225`](archive-shared-pictures.index.json) | 43 | 10,102,040 | `6802d4871bdb43fc6b0efe54448f42c72dd2b3962ce6fd12baba046f2ccefdbd` |
| Whole views of three final models | [`whole-views-20261225`](archive-whole-views.index.json) | 17 | 13,187,947 | `f181bef56a9db2df7795cbcc82ba86009d4ea87fe4534d99192d972de7db1ede` |

- **Fetch** into a new folder outside the repository: `pnpm assets workspace --index art-direction/studies/2026-12-25-frontier-weapons/archive-NAME.index.json --all --output NEW_FOLDER`.
- **Next:** Mike accepts, corrects or rejects each design. Then check the grips on the Mac that holds the approved body. [WPN03–WPN05](../../../docs/maintainers/weapons.md) own acceptance, pictures and showing the weapons in the game.
