# Natural resources: pictures, models and play checks

**State, December 26, 2026:** made and used while the [trees and rocks](../../../docs/features/destructible-environment/README.md) and [metals](../../../docs/features/resources-and-crafting/README.md) features were built. Archived in S3 and checked. The looks are stand-ins that agents made in code. Mike hasn't chosen or approved any of them.

This record tells the next person where the files are and how to use them. The [handoff](../../../docs/projects/resources-and-crafting-tech-design.md#project-resync) says what to do next.

## What is in the archive

| Folder | Contents |
| --- | --- |
| `pictures/` | Fourteen pictures. Screenshots of a packaged client (copper rock, felling with marked fall, low wall, workshop by day, cut marks), sheets of ore rocks, piles, workshop pieces, low walls, all menu pictures, plus RCR09 cold-inspection contact sheets (`rcr09-mines-and-clues.png` and `rcr09-erebite-comparison.png`). |
| `models/` | 49 models in glTF: eight ore rocks, clay banks, five lost-mine mouth stages (`mine.rubble`–`mine.worked-out`), five inspectable landscape clues (`clue.mine-*`), 23 piles (including `erebite_ore` and `erebite_bar`), five workshop pieces and a run of low wall. The game builds these from [`workshop.py`](../../../apps/unreal/tools/workshop.py) while the client is packaged, so change the script and not these files. |
| `tools/` | Scripts that export the models, draw the sheets, count the deposits that fit on other maps, measure a world's first message, and build the server and client. |
| `play-checks/` | Scripts that play the rules on a real server without a window (including `mine.mjs` and `mine_ridge.mjs` for RCR09), with a guide, results and known faults. Start with its `README.md`. |

`workshop-by-day.png` still shows stones as white cones and flint as gray eggs. `sheet-piles.png` shows the models that replaced them.

## Private archive (2026-12-26)

`study` revision of owner `collection/art-studies`, asset `natural-resources-20261225`, in `art-studies` / `curated-private`. Uses are `private-study`, `source`, `offline` and `recovery`. The screenshots show licensed scenery and characters, so the archive stays private.

| Revision and file list | Files | Bytes | Manifest SHA-256 |
| --- | --- | --- | --- |
| [`20261226-rcr09-02`](archive.index.json) (latest — adds RCR09 mine mouths, clues, erebite models, preview sheets and play-checks) | 199 | 50,229,750 | `a9b3d2973fbf02db7a50fbccecf32e18f458393b0d85da36090b9425a5a67781` |
| `20261226-handoff-01` | 159 | 45,391,164 | `c6f1f1a5a4bdeedae0214a5a1abc495d24d5149618a1f99ad985bfa0388dfe91` |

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
- Iron and steel, and copper-colored orichalcum and bronze, are close in the menu pictures. Erebite (`rcr09-erebite-comparison.png`) is obsidian-black with a deep violet shine, clearly darker than iron, steel and skysteel.
- The five mine-mouth stages (`mine.rubble`–`mine.worked-out`) share one squared cut-stone doorway set into an earthen bank and read clearly apart from ordinary rock; the five clues (`clue.mine-*`) read distinctly on the ground (`rcr09-mines-and-clues.png`).
- Every metal of one shape is one model in another color.
