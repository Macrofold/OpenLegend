# Natural resources: pictures, models and play checks

**State, December 26, 2026:** made and used while the [trees and rocks](../../../docs/features/destructible-environment/README.md) and [metals](../../../docs/features/resources-and-crafting/README.md) features were built. Archived in S3 and checked. The looks are stand-ins that agents made in code. Mike hasn't chosen or approved any of them.

This record tells the next person where the files are and how to use them. The [handoff](../../../docs/projects/resources-and-crafting-tech-design.md#project-resync) says what to do next.

## What is in the archive

| Folder | Contents |
| --- | --- |
| `pictures/` | Twelve pictures. Screenshots of a packaged client: breaking a copper rock, felling with the marked fall, standing on a low wall, a workshop by day, and cut marks before they were fixed. Sheets of every ore rock, pile, workshop piece and low wall, and of all 95 menu pictures. |
| `models/` | 37 models in glTF: eight ore rocks, clay banks, 21 piles, five workshop pieces and a run of low wall. The game builds these from [`workshop.py`](../../../apps/unreal/tools/workshop.py) while the client is packaged, so change the script and not these files. |
| `tools/` | Scripts that export the models, draw the sheets, count the deposits that fit on other maps, measure a world's first message, and build the server and client. |
| `play-checks/` | Scripts that play the rules on a real server without a window, with a guide, results and known faults. Start with its `README.md`. |

`workshop-by-day.png` still shows stones as white cones and flint as gray eggs. `sheet-piles.png` shows the models that replaced them.

## Private archive (2026-12-26)

`study` revision of owner `collection/art-studies`, asset `natural-resources-20261225`, in `art-studies` / `curated-private`. Uses are `private-study`, `source`, `offline` and `recovery`. The screenshots show licensed scenery and characters, so the archive stays private.

| Revision and file list | Files | Bytes | Manifest SHA-256 |
| --- | --- | --- | --- |
| [`20261226-handoff-01`](archive.index.json) | 159 | 45,391,164 | `c6f1f1a5a4bdeedae0214a5a1abc495d24d5149618a1f99ad985bfa0388dfe91` |

**Fetch** into a new folder outside the repository. This needs the Open Legend AWS sign-in:

```sh
AWS_PROFILE=openlegend AWS_REGION=us-east-2 pnpm assets workspace --index art-direction/studies/2026-12-25-natural-resources/archive.index.json --all --output NEW_FOLDER
```

Downloaded files are read-only. To use the play checks, copy them and make them yours, then follow their `README.md`:

```sh
cp -R NEW_FOLDER/play-checks MY_CHECKS && chmod -R u+w MY_CHECKS && chmod +x MY_CHECKS/play.sh
```

**Add to it** with a new revision under the same asset, by the steps in [Asset workflow](../../../docs/asset-workflow.md). If the store answers “busy” or a sign-in times out during a large upload, run `publish` again with the same operation name. It continues where it stopped.

## What the pictures show about the looks

- Ore colors can be told apart up close. Nobody has tried it from across a camp ([RCR07](../../../docs/maintainers/resources-and-crafting.md#rcr07--how-it-looks-and-sounds)).
- Iron and steel, and copper-colored orichalcum and bronze, are close in the menu pictures. Erebite should be clearly darker than iron.
- Every metal of one shape is one model in another color.
