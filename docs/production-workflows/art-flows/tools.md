# Tools and defaults

Which platform and model each stage of the [art workflow](README.md) uses, how to run it, what it costs and how to recover a job. Everything on this page is volatile: model names, prices and options change monthly. Each section gives the date it was last checked. **Before relying on a value, check it again** (`higgsfield model get <id>`, the vendor's pricing page) and update this page when it has changed. The workflow pages never name a model; only this page does.

## Presets and overrides

| Preset               | Meaning                                                                                                                                                                                                                                                                                                |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `standard` (default) | Every stage uses the [default roster](#default-roster). Image and geometry generation use Higgsfield; new or replacement compatible human motion starts with the [human-motion route](#human-motion-generation). "Regular", "manual" and "standard" all mean this.                                     |
| `higgsfield`         | Keeps Higgsfield for its supported image, geometry and rigging stages. It does not silently override the shared motion-source order; an explicit motion-source request can do that.                                                                                                                    |
| `both`               | A comparison of Higgsfield against direct routes, from one frozen input set ([comparisons](README.md#8-compare-tools-or-methods)). The direct side uses the OpenAI Images API for 2D and an authorized direct 3D account; a stage with no authorized direct route is excluded, and the record says so. |

**Overrides.** A request may name a platform or model for any stage: "concepts with Nano Banana Pro", "3D with Tripo", "views with Seedream". The named tool replaces that stage's default only; every other stage keeps the preset.

- If the named tool is reachable through an already-connected platform (many are on Higgsfield), use it there.
- If it needs an account, key, plan or installation that is not set up, prepare everything else and ask Developer. Never sign up, buy, install an unreviewed tool or reuse a credential authorized for something else.
- If a name is ambiguous ("Banana"), use the closest current model on a connected platform and say which.
- Label a mixed route honestly: in a comparison, never substitute another generator and still call the result single-platform.

## Default roster

Checked 2026-10-31. "Connected" means usable today without new accounts or keys.

| Stage                           | Default                                                                                                                                                                                                                                                                                                                                                                                          | Alternatives you can name                                                                                                                                                                                                  |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Concept images                  | **GPT Image 2.5 on [Higgsfield](#higgsfield)** (`gpt_image_2_5`, quality `high`, `2k`)                                                                                                                                                                                                                                                                                                           | Nano Banana 2.1, Nano Banana Pro, Nano Banana 2, Seedream 5.0 Pro, FLUX.2 on Higgsfield; the [OpenAI Images API](#openai-images-api) or the host's built-in image tool when named; Midjourney ([manual only](#midjourney)) |
| Reference views and image edits | **GPT Image 2.5 on Higgsfield**, editing with the concept and accepted views as references                                                                                                                                                                                                                                                                                                       | **Nano Banana 2.1** (`nano_banana_2_1`, up to 14 references, `--thinking_level high`) or **Seedream 5.0 Pro** on Higgsfield (faces, character sheets); Nano Banana Pro on Higgsfield (up to 14 references)                 |
| Image to 3D                     | **Three candidates on Higgsfield** (connected) on the full path: two from Multi-Image to 3D (Meshy) with different seeds, one from Tripo H3.1 Multiview; **one Meshy candidate** on the simple path ([details](#image-to-3d))                                                                                                                                                                    | Hunyuan3D v3 and Meshy 7 single-image on Higgsfield; direct Meshy, Tripo, fal.ai models ([opt-in](#other-platforms-opt-in))                                                                                                |
| Library sources                 | [Approved sources](#library-sources)                                                                                                                                                                                                                                                                                                                                                             | Other CC0 or properly licensed sources, after rights review                                                                                                                                                                |
| Cleanup, fitting, export        | **Blender 5.2+** ([details](#blender)) headless scripts with [`art-tool.py`](../../../scripts/art/art-tool.py), [`garment-fit.py`](../../../scripts/art/garment-fit.py) (native modifier fitter), and [`check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py)                                                                                                                | [Interactive Blender MCP](blender-mcp.md) for live visual diagnosis, RAM fix prototyping, X-ray audits, and replayable surgical polish                                                                                     |
| Engine import, shaders & cloth  | **Unreal Engine 5** (`UE 5.9.0` baseline, [details](#unreal-engine-5)): Interchange (`FBX`/`glTF`/`USD`), Nanite, Skeletal LODs, **Substrate** / Master Materials (`BC7`/`BC5` + `MikkTSpace` + Detail Normals), MetaHuman Creator, IK Retargeter, Pose Driver RBF, `RBAN` / `AnimDynamics`, Chaos Cloth/Outfit Assets, Mutable (`CustomizableObjectNumBoneInfluences=Eight`), HairStrands Groom | —                                                                                                                                                                                                                          |
| Human rig                       | New people use the pinned canonical body/rig family in [`foundation-sources.json`](../../../scripts/art/person_transfer/foundation-sources.json) (`activeBodyFamily`, validated by `people.validate_body_family()`). The existing [automatic rigging route](#rigging-and-clips) serves eligible standalone bipeds.                                                                               | Unreal MetaHuman Creator / Control Rig, Blender hand authoring, Mixamo or AccuRIG under their applicable terms. [People procedure](people.md)                                                                              |
| Nonhuman rig                    | Blender's bundled **Rigify** templates (basic quadruped, horse, cat, wolf, bird, shark) or a hand-built armature + Unreal Control Rig                                                                                                                                                                                                                                                            | Tripo's creature rig types (direct Tripo, opt-in)                                                                                                                                                                          |
| Clips                           | **Kimodo** for new/replacement compatible human motion and shared motion-library authoring; retarget natively via **Unreal IK Retargeter** or offline via `art-tool.py clips` ([procedure](animation.md), [readiness](#human-motion-generation))                                                                                                                                                 | Licensed clip libraries; Blender authoring; Mixamo (manual); explicit alternative motion services ([access](#other-platforms-opt-in))                                                                                      |
| UI composition and typography   | **Claude Design** ([notes](#claude-design))                                                                                                                                                                                                                                                                                                                                                      | A native layout or vector tool, or an Unreal UI preview                                                                                                                                                                    |
| Review sheets                   | [Image and turntable sheets](#review-sheets)                                                                                                                                                                                                                                                                                                                                                     | —                                                                                                                                                                                                                          |
| Look check                      | **Unreal Engine 5** neutral look-dev studio level inside `apps/unreal` (both **Lumen** daylight/shade/warm firelight and active economical `DefaultEngine.ini` client profile, ACES/AgX)                                                                                                                                                                                                         | Blender Cycles raking-clay + PBR boards for upstream Gate 1/Gate 2 triage                                                                                                                                                  |
| Preservation                    | `pnpm assets` ([asset workflow](../../asset-workflow.md#publish-an-exact-revision))                                                                                                                                                                                                                                                                                                              | —                                                                                                                                                                                                                          |

The October 31, 2026 Higgsfield choice still applies to image and geometry generation ([OD1](../../projects/art-workflow-feature-spec.md#od1--default-generation-platform)). The November 5 motion decision makes Kimodo the core human-motion authoring source below; adequate accepted clips remain reusable. Higgsfield's terms let it train on uploads ([rights and data](#image-to-3d)); a design Developer wants kept private goes through a route they name for it.

**Settings to state explicitly every time** (defaults are often wrong for art):

- **GPT Image 2.5:** quality (Higgsfield defaults to `low`), resolution (defaults to `1k`), aspect ratio, background (`opaque` or `transparent`), and variant (`flare` or `sunburst`).
- **Nano Banana Pro:** resolution and aspect ratio.
- **Seedream 5.0 Pro:** resolution, aspect ratio and background removal.
- **Image to 3D:** texture (Meshy multi-image defaults to untextured), pose mode, topology and polycount and, when rigging, the real height.

**Historical whole-person pricing, October 31 proof run.** This is evidence for the former route, not a current new-person procedure or quote; new-person estimates depend on the accepted [parts design](../../maintainers/art/people.md). The parts-based people route has no qualified total cost yet. The recorded operation costs were: four views at about 11 credits (plus about 3 for each view redone), two Meshy candidates at 30 each, one Tripo candidate at 15, and a rig at 8 (one rigging job; `Walk` and `Run` come from the motion study's clips at no cost). That is about 95–110 credits, roughly $3.70–5.40 at the Plus plan's value, inside the $10 ceiling; three concepts add about 8. The former simple whole-person route was estimated at about 38 credits (roughly $1.50–1.85): one Meshy candidate from the sheet's front view at about 30 (the charge measured with four views; one image is not yet measured) and the rigging job at 8, or about 30 for a static model; a generated front view adds about 3. Record the real charges rather than trusting this estimate ([the proof run's record](../../../art-direction/studies/2026-10-31-character-sheet-proof/README.md) shows how). For the separate-parts pilot, estimate each missing source independently and record the actual total, including fitting effort. Reused parts need no new generation.

## Estimate and record cost

- **Before each paid batch,** estimate it and add it to the task's running total against the [$10 ceiling](README.md#6-spending).
- **Higgsfield:** `higgsfield generate cost <model> [same options as create]` prints the credits without creating a job. Local image paths are uploaded to estimate, so only estimate with images you are about to use. `higgsfield account status` shows the balance; record it before and after each batch, and `higgsfield account transactions` gives the exact charges afterwards.
  - The estimator does **not** support `multi_image_to_3d` or `3d_rigging` (checked 2026-10-31); use the figures below and read the real charge from the transactions afterwards.
  - **Dollar value:** Plus is 1,200 credits a month for $59 billed monthly or $47 a month billed annually, about **$0.039–0.049 per credit** ([pricing](https://higgsfield.ai/pricing), checked 2026-10-31). Credits do not roll over.
  - The plan's unlimited and free generations do not apply to CLI or MCP use; every CLI job spends credits.
- **OpenAI Images API:** charged per image by model, quality and size on OpenAI's [pricing page](https://platform.openai.com/docs/pricing). The [direct-method study](../../../art-direction/studies/2026-10-18-interface-direct-method/README.md) spent $1.90 for 36 GPT Image 2.5 requests. Record the request count and the reported usage.
- **Plan quotas:** Claude Design uses Developer's claude.ai plan quota; record the share used when visible. Blender, the asset tools and library sources cost nothing to run.

Higgsfield credit costs (checked 2026-10-31 with the CLI estimator and the account's own charges; 1:1 aspect):

| Model                                               | Credits                                                                                                                 |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| GPT Image 2.5 (`gpt_image_2_5`)                     | low 1K 0.25 · medium 0.5 · high 1K 1.5 · **high 2K 2.75** · max 4K 15                                                   |
| Nano Banana 2.1 (`nano_banana_2_1`)                 | **2K 2** (checked 2026-11-12 at `3:2` `2528 × 1696` with `thinking_level=high`)                                         |
| Nano Banana Pro (`nano_banana_pro`)                 | 1K or 2K 2 · 4K 4                                                                                                       |
| Nano Banana 2 (`nano_banana_flash`)                 | 1K 1.5 · 2K 2 · 4K 3                                                                                                    |
| Seedream 5.0 Pro (`seedream_v5_pro`)                | 1K 1.25 · 2K 2.5                                                                                                        |
| FLUX.2                                              | Pro 1K 1 · Max 2K 6                                                                                                     |
| Multi-Image to 3D (`multi_image_to_3d`)             | Not estimable; **charged 30** textured with quad remeshing (four views, 2026-10-31)                                     |
| 3D Rigging (`3d_rigging`)                           | Not estimable; **charged 8** per job with one library clip; a failed job was refunded                                   |
| Meshy 7 Image to 3D (`meshy_v7_image_to_3d`)        | textured 38 · untextured 25 · with rig 44 · rig and clip 47.5                                                           |
| Tripo H3.1 Multiview (`tripo_h3_1_multiview_to_3d`) | 9 · detailed geometry 15 · detailed texture 12 · both 18 · quad adds 1.5 (detailed geometry with quad was charged 16.5) |
| Hunyuan3D v3 (`hunyuan3d_v3_image_to_3d`)           | 11 · with PBR 15 · geometry only 7                                                                                      |

## Recover a job

- **Higgsfield:** `higgsfield generate list` shows recent jobs; `higgsfield generate get <job_id>` shows one; `higgsfield generate wait <job_id>` waits for it and prints the result. Never resubmit while a job's status is uncertain. Download results immediately: provider storage is temporary (Meshy keeps API outputs for 3 days), and links expire.
- **OpenAI Images API:** requests are synchronous. A timed-out request may still have been charged; record it as uncertain, check the usage dashboard, and do not repeat it blindly.
- **Claude Design:** a round sends no completion signal; check the canvas about every 4 minutes.

## Review sheets

- **Turntable sheet:** [`art-tool.py sheet models`](../../projects/art-workflow-tech-design.md#42-sheet-one-picture-to-compare) renders every candidate at one scale beside the look's reference figure (named in the [production notes](../../../art-direction/decisions.md#how-the-current-look-changes-production)): orthographic front, right, back, left and three-quarter columns, named across the top, in plain clay and material colour. Pass `--fit-height` to compare raw candidates whose units differ. A model whose "front" column shows its back faces the wrong way; fix that before anything else.
- **Image sheet:** every candidate, labelled with its ID, at the same size on one neutral background, with the source first. Any layout tool or a short local script works (`sheet images` is not built). Save it as `review/<stage>-sheet.png`.
- **Look sheet:** captures from the **Unreal Engine 5** look-dev studio level ([Step 10](3d-models.md#step-10--export-and-check-in-the-games-look)), cropped to each candidate beside the source view and reference figure under Lumen daylight, shade, and warm firelight, showing what the native game actually renders.

## Higgsfield

Checked 2026-10-31 with CLI 1.2.2, signed in on Developer's machine (Plus plan). Higgsfield supplies generation and editing; the workflow's coordinator still owns scope, inspection, preservation and the final result.

**Access.**

- **Use the existing session.** Reuse the signed-in CLI (`higgsfield account status`). If sign-in is needed, run `higgsfield auth login` and let Developer finish the browser step. Never request passwords or codes, and never store them in a record.
- **Prefer the CLI.** It is the established route; an official MCP connection or the website can serve when a host lacks it. A browser login does not authenticate the CLI.
- **Billing:** the separate pay-as-you-go developer API has its own USD balance and no 3D models. Do not buy plans or top-ups without Developer's authorization.
- **Optional skill:** the first-party [Higgsfield skill](https://github.com/higgsfield-ai/skills) is useful background; review and pin it before installing.

**Terms** (updated 2026-10-23): Higgsfield claims no ownership of outputs and does not restrict their commercial use; agent activity through the CLI counts as the account holder's own. Retention varies by plan, so download promptly ([terms](https://higgsfield.ai/terms-of-use-agreement)).

**Find models and options.**

- **List models:** `higgsfield model list` shows every model.
- **One model's options:** `higgsfield model get <id> --json` shows its parameters, enums and defaults. Read it before building a command, since defaults and IDs change.
- **Current IDs:**
  - Images: `gpt_image_2_5`, `nano_banana_2_1`, `nano_banana_pro`, `nano_banana_flash`, `seedream_v5_pro`, Flux 2.0 variants.
  - 3D: `multi_image_to_3d`, `tripo_h3_1_multiview_to_3d`, `meshy_v7_image_to_3d`, `hunyuan3d_v3_image_to_3d`.
  - Rigging: `3d_rigging`.
- **Avoid stale options:** do not use options that the underlying vendor has retired, such as Meshy's `lowpoly` model type (retired 2026-10-30).

**Limits found in use** (2026-10-31):

- **At most 8 jobs run at once** per account. Further submissions are refused with `rate_limit_reached` and not charged; submit in batches of 8 or fewer and resubmit only the refused jobs.
- **Uploads take images, video, audio and documents, not models:** `higgsfield upload create model.glb` fails ("Cannot detect media type"). A model reaches a later job, such as rigging, only as an earlier job's result URL.
- **An upload occasionally fails with HTTP 520;** repeating the same command worked.

**Images.**

```sh
higgsfield generate create gpt_image_2_5 --prompt "$(cat concepts/c01.prompt.txt)" \
  --quality high --resolution 2k --aspect_ratio 2:3 --background opaque --variant flare --wait
higgsfield generate create gpt_image_2_5 --prompt "$(cat views/v01-back.prompt.txt)" \
  --image views/v01-front.png --image concepts/c02.png \
  --quality high --resolution 2k --aspect_ratio 2:3 --background opaque --variant flare --wait
```

**References.**

- `--image` (an alias for `--image-references`) accepts a local path, an upload ID or a previous job ID. Repeat it for several references; Nano Banana Pro takes up to 14 and Seedream 5.0 Pro up to 10.
- Name each reference's role in the prompt (identity, material, palette, construction or composition) and change one thing per edit.
- Check whether a model treats a reference as style, identity or a start image before running dependent work. If the primary multi-reference editor triggers a false-positive safety refusal on an innocuous view, reword once in plain, honest terms, then [ask Developer before switching models](../../../.agents/rules/swarming/creative.md#never-use-a-lower-model-for-art). If he approves a second multi-reference model (`seedream_v5_pro` or `nano_banana_2_1`), condition it on the accepted front and profile views so landmark heights stay aligned.
- Never upload an undifferentiated pile of references, anything private, or a reference whose rights forbid it.

**Finishing tools.** Upscaling, layer separation and background removal are available. Upscale only outputs worth keeping, and inspect them again for altered ornament or invented detail. A "Layers" result is not proof of an editable layered source or clean alpha. If a required production format is not supported, keep the concept, finish it with another authorized tool, and record the limit.

**Canvas** (optional) saves a reusable node graph for repeated work: the brief and references feeding direction nodes, each anchor feeding its own edit nodes. Name it with the study ID, run only the needed nodes, and record the link plus a portable text recipe in the study record. A saved graph does not guarantee identical regeneration or an exportable source.

**Download and preserve.** Fetch originals and meaningful revisions from the finished job, then save them through the workflow's [preservation rules](README.md#9-preserve-and-resume). Publishing to a public Higgsfield profile is never required.

Sources (checked 2026-10-24 unless noted): [CLI and model catalog](https://github.com/higgsfield-ai/cli) · [agent connection](https://higgsfield.ai/creator-hub/help-center/integrations/how-do-i-connect-higgsfield-to-ai-agent) · [MCP and automated-generation billing](https://higgsfield.ai/creator-hub/help-center/integrations/what-is-higgsfield-mcp) · [developer API](https://higgsfield.ai/creator-hub/help-center/integrations/what-is-the-higgsfield-api) · [Canvas](https://higgsfield.ai/creator-hub/help-center/tools/how-do-i-use-canvas) · [assets and downloads](https://higgsfield.ai/creator-hub/help-center/getting-started/whats-in-my-higgsfield-account) · [Layers](https://higgsfield.ai/higgsfield-layers) · [pricing](https://higgsfield.ai/pricing) (2026-10-31).

## Image to 3D

On the full path the default makes three candidates from the same clean views ([Step 3](3d-models.md#step-3--make-clean-reference-views)): two from **Multi-Image to 3D**, which runs Meshy, and one from **Tripo H3.1 Multiview**, a different model whose mistakes differ. The simple path makes one Multi-Image to 3D candidate from its single image; Meshy candidates face the front as delivered, so the rigger can take it directly. Options checked with `higgsfield model get` on 2026-10-31.

**Do not substitute model capabilities by vendor name.** The video's direct Tripo P2 is not the documented Higgsfield H3.1 route below. [P2's current API](https://developers.tripo3d.ai/en/models/p2) explicitly excludes `generate_parts`, `smart_low_poly` and `geometry_quality` (checked November 5, 2026). Separate production jobs or manually separated source pieces remain possible; no automatic parts API or P2 account is selected. Use the actual route's inspected schema before dispatch.

**Multi-Image to 3D** (`multi_image_to_3d`):

| Option                                            | Use                                                                                                                                                                                                                                                                            |
| ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `--image` × 1–4                                   | The clean views, **front first** (Meshy treats the first image as the front)                                                                                                                                                                                                   |
| `--should_texture true`                           | Required for a textured model and for rigging; it defaults to `false`. `--enable_pbr true` adds PBR maps                                                                                                                                                                       |
| `--pose_mode a-pose`                              | Bodies (`t-pose` only when the rig route asks for it)                                                                                                                                                                                                                          |
| `--topology quad` or `triangle`                   | Request quads only when their editable layout helps the source work. Neither face type guarantees deformation or runtime savings; inspect the exported triangles, materials and joints                                                                                         |
| `--target_polycount N`, `--should_remesh true`    | Counts quads (triangulated output is ~2×). Request **30,000–50,000** quads (`60,000–100,000` tris) for hero sculpt donors or Nanite static props so silhouettes and folds stay crisp before retopology or Unreal LOD generation. Measure the result with `art-tool.py report`. |
| `--symmetry_mode`                                 | Accepted, but Meshy has ignored it since May 2026; make asymmetry clear in the views instead                                                                                                                                                                                   |
| `--seed N`                                        | Vary between candidates; a seed does not reproduce identity across separate generations                                                                                                                                                                                        |
| `--enable_rigging true --rigging_height_meters H` | An automatic humanoid rig at the real height (needs texture). The connected `3d_rigging` route uses the provider's raw candidate; it cannot upload a locally cleaned model ([rigging](#rigging-and-clips))                                                                     |

Compared with Meshy's own API, this route cannot choose the Meshy model version, geometry resolution, texture resolution, image enhancement or output formats. Use [direct Meshy](#other-platforms-opt-in) when one of those matters.

**Tripo H3.1 Multiview** (`tripo_h3_1_multiview_to_3d`), measured on nine runs on 2026-10-31:

- **Facing and view order:** whatever `--orientation` says, the model comes back with the first image's view on its +X side in Blender. Front-first views (front, left, back, right, the order Tripo and fal document) therefore give a model facing sideways: fine for comparison or a static model (normalize with `--rotate-deg -90`), but it cannot be rigged ([rigging](#rigging-and-clips)). For a front-facing model, give the views as **left, back, right, front** with `--texture_alignment geometry`. With the default `original_image` alignment, that order textured the model almost black.
- **Format:** `--quad true` returns an FBX file (saved under a `.glb` name), which the Higgsfield auto-rigger refuses (fine for Blender/Unreal Interchange when rigging locally). Leave quad off when feeding the Higgsfield rigger directly.
- **Texture:** PBR is on by default (`BaseColor`, `Roughness`, `Metallic`, `Normal` at `2048²`), which imports cleanly into Unreal Engine 5 (`BC7`/`BC5` + Texture Streaming). Use `--pbr false` only when baking fresh maps from the donor in Blender.
- **Budget:** `--face_limit 50000` (or `100000` for Nanite static donors) preserves rich silhouette and crease fidelity for Unreal Engine 5.
- **Quality:** `--geometry_quality detailed` and `--texture_quality detailed` for the finer versions.

**Hunyuan3D v3** (`hunyuan3d_v3_image_to_3d`) takes one image. Set `--face_count` explicitly (for example `50000–100000` for hero donors), because it defaults to 500,000. `--polygon_type quadrilateral` gives quads, but only together with `--generate_type LowPoly` (a rule in the model's schema). Useful as a cheap shape check for props.

```sh
# zsh: keep each flag and path a separate word by using arrays. V is the study's views folder.
V=~/Documents/ChatGPT/OpenLegend-art/<study-id>/study/views
MESHY=(--image "$V/v01-front.png" --image "$V/v01-back.png" --image "$V/v01-left.png" --image "$V/v01-right.png")
# This order and geometry-aligned texture make Tripo's model face the front, ready to rig.
TRIPO=(--image "$V/v01-left.png" --image "$V/v01-back.png" --image "$V/v01-right.png" --image "$V/v01-front.png")
MESH=(--should_texture true --enable_pbr true --pose_mode a-pose --topology quad --should_remesh true --target_polycount 40000)
higgsfield generate create multi_image_to_3d "${MESHY[@]}" "${MESH[@]}" --seed 11 --wait --json
higgsfield generate create multi_image_to_3d "${MESHY[@]}" "${MESH[@]}" --seed 23 --wait --json
higgsfield generate cost   tripo_h3_1_multiview_to_3d "${TRIPO[@]}" --geometry_quality detailed --texture_alignment geometry --face_limit 50000
higgsfield generate create tripo_h3_1_multiview_to_3d "${TRIPO[@]}" --geometry_quality detailed --texture_alignment geometry --face_limit 50000 --wait --json
```

Submit at most 8 image jobs at once, and save each job's JSON beside its download: the result URL inside it is what rigging needs. Send Tripo multiview jobs one at a time, or in two queues: on November 4, 2026, seven sent together (28 uploads of 5–6 MB views) had created no job after 17 minutes and charged nothing, while one alone finished in 3.5 minutes.

#### Generated heads

The recipe below made replacement study heads. For an adjustable family head, use an isolated sculpt as the reference, transfer the canonical face layout and check the controls, eyes and neck seam. Author and fit hair separately. Production requires the qualified kit described in the [people procedure](people.md) and the [technical design](../../projects/people-from-parts-tech-design.md).

The [head pass](3d-models.md#give-a-person-a-generated-head) gave Sela and seven more people sculpted heads in November 2026 (the [character fixes study](../../../art-direction/studies/2026-11-03-character-fixes/README.md#faces-for-the-rest-of-the-cast) holds the recipes):

- **Views:** GPT Image 2.5 with `--quality high --resolution 2k --aspect_ratio 3:4 --background opaque`, 2.75 credits each ([what to show](people.md#from-a-description-to-separate-parts)). The front takes the sheet as `--image`, when there is one; the other views take the front view and the sheet.
- **Head:** Tripo H3.1 Multiview with the views as **left, back, right, front**, `--geometry_quality detailed --texture_quality detailed --texture_alignment geometry --pbr false --face_limit 20000`, 18 credits. All eight heads came back facing the front with 16,900–19,400 triangles and one 4096² map, which the graft reduces to 2048².
- **Not picked:** Hunyuan3D v3 from the front view (`--face_count 40000`, its minimum; 15 credits) gave a strong face but a smooth helmet of hair with two lumps at the back, and blotched cheeks.
- **One historical head pass** cost about 29 credits (four views and one head), roughly $1.15–1.40; mirroring the left view for the right saves 2.75. One head serves all that person's outfits.

**Rights and data** (checked 2026-10-31):

- **Higgsfield** lets you keep and use outputs commercially, but its terms let it train on uploads and outputs. The only way to stop future use is to delete the content or the account; Enterprise agreements are excluded. Whether the providers behind it (Meshy, Tripo and others) may train on routed content is not stated ([terms](https://higgsfield.ai/terms-of-use-agreement)).
- **Meshy (direct):** paid users own their outputs. Meshy may train on non-Enterprise content unless the customer opts out by emailing support@meshy.ai, with no stated drawback. API outputs are deleted after 3 days ([terms](https://www.meshy.ai/terms-of-use)).
- **Tripo (direct):** paid users have rights to their outputs, and Tripo does not train on their content ([terms](https://developers.tripo3d.ai/en/terms)).
- **OpenAI Images API:** does not train on API data by default and keeps it up to 30 days for abuse monitoring ([business data](https://openai.com/business-data/)).
- **Uploads:** never upload a reference whose license or privacy forbids it. [OD8](../../projects/art-workflow-feature-spec.md#od8--training-on-uploaded-art) covers how to handle designs Developer wants kept out of training data.

## Human motion generation

Checked 2026-11-06. **Kimodo is the core source for new and replacement compatible human motion,**
including the shared animation library. Reuse accepted results across compatible characters;
existing library availability is not a reason to defer generation requested by the brief.
This does not select a model/rigging provider for creatures or
replace a supplied character's rig. See [Animation authoring](animation.md) for the shared procedure
and the [NVIDIA research record](../../../art-direction/research/3d-pixel-worlds/nvidia-animation-2026-11-04.md)
for source links and release/access evidence.

**Execution status: source generation verified; target conversion pending.** The
[one-call source proof](../../../art-direction/studies/2026-11-05-kimodo-api-test/README.md)
establishes authorized API access, a BVH export, source-skeleton import in Blender 5.2.3 and Developer's
preview acceptance. AF15 still owns the maintained request/import/assembly tools and AF16 the
source-to-target checks. The current helper has no direct SOMA/BONES mapping or BVH import;
no character, clothing, loop or runtime result has been qualified by this source proof.

| Route                                                      | Intended use and status                                                                                                                                                                                                                                                           |
| ---------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Replicate `sprited/kimodo`, explicitly pinned SOMA-RP v1.1 | Selected hosted source; API generation and BVH source import verified in the linked proof. Read the authorized `REPLICATE_API_KEY` at use and reserve bounded spend. Target-rig adaptation remains pending. This is a third-party deployment, not NVIDIA's hosted production API. |
| Official Kimodo v1.2                                       | Optional self-hosted route and a later upgrade candidate. Its checkpoint, skeleton/export behavior, dependencies, hardware, license and target mapping require their own qualification. Never silently substitute it for the hosted v1.1 pin.                                     |
| MotionBricks                                               | Optional offline pose-conditioned transition authoring when a requested asset needs it. Bake and retarget the output through the same target checks. No runtime inference service is part of this workflow.                                                                       |

### Prompting and controls

Use `A person [action and direction] [pace or manner] [essential posture or contact]` as a starting
shape, not a required parser grammar. Describe one action, or two closely related actions, with
moderate detail. Translate character lore into observable movement; leave appearance and camera
instructions to their own stages. For example: `A person walks slowly forward carrying a heavy
crate in both hands at waist height` or `A person raises their right hand in a hesitant greeting
while standing still`. These are authored examples, not qualified clips. NVIDIA recommends this
level of detail over vague verbs or exhaustive joint choreography. [Prompting guidance](https://research.nvidia.com/labs/sil/projects/kimodo/docs/key_concepts/limitations.html).

Start with locomotion, gestures, everyday work or supported combat; unusual actions need an
audition rather than an assumed capability. Allocate enough duration for the action to finish.
For an explicitly requested connected sequence, each segment must restate its action/context;
allow time for the transition at the start of the next segment. Keep ordinary single-clip requests
as one clause without periods, because this host uses periods to split segments. Connected
sequences remain outside the initial single-segment helper. [Sequence behavior](https://research.nvidia.com/labs/sil/projects/kimodo/docs/user_guide/cli.html).

Use pose/path/hand/foot constraints when exact placement matters; text alone does not specify an
object's geometry or guarantee a grip. Prefer sparse, reachable targets consistent with the prompt
(NVIDIA recommends fewer than 20 keyed frames per constraint type, except dense root paths).
Keep foot/constraint postprocessing enabled. [Constraint guidance](https://research.nvidia.com/labs/sil/projects/kimodo/docs/key_concepts/limitations.html).
The pinned API's `constraints_json` is an uploaded-file URI, not inline JSON. Native guidance
weights and transition-frame controls are absent from this hosted schema; do not send unsupported
fields. Coordinate conversion and target checks follow [technical §11.3](../../projects/art-workflow-tech-design.md#113-acquire-one-kimodo-candidate).

### Hosted Kimodo request profile

This is the maintained request shape for one candidate; the walk illustrates the fields, not a requirement to replace an adequate clip. The [immutable deployment schema](https://replicate.com/sprited/kimodo/versions/17111248e89aa145d768cc1e5f7baae228f69d854b996b860becfee287379545/api) defines the fields. The source proof used this API shape through an external test script; the maintained AF15 helper remains planned.

```json
{
  "version": "17111248e89aa145d768cc1e5f7baae228f69d854b996b860becfee287379545",
  "input": {
    "prompt": "A person walks forward at an even pace",
    "model": "Kimodo-SOMA-RP-v1.1",
    "duration": 4,
    "seed": 42,
    "num_samples": 1,
    "diffusion_steps": 100,
    "postprocess": true,
    "root_margin": 0.04,
    "output_format": "bvh",
    "output_delivery": "individual",
    "include_auxiliary": true,
    "filename_prefix": "openlegend_walk_c01",
    "sample_index": 0,
    "preview": true,
    "image_size": 512
  }
}
```

Use one natural-language segment, normally 2–5 seconds and at most the upstream 10-second limit. Periods delimit segments in this wrapper; write a single clause. BVH is the initial source; a provider GLB needs separate evidence that it imports as a usable armature. The API returns an array of output URIs. Download and preserve required files within one hour, retaining the prediction ID for recovery. [Tech design §11.3](../../projects/art-workflow-tech-design.md#113-acquire-one-kimodo-candidate) owns bounded submission, artifact selection and recovery. No settings here imply a qualified target export.

Prefer a repeatable CLI/API and headless conversion over requiring a Blender GUI plugin. Exact
commands and mapping implementation belong to [tech design §11](../../projects/art-workflow-tech-design.md#11-nvidia-motion-authoring)
and remain prospective until AF15 ships. If the hosted candidate cannot meet the export, license,
quality or cost requirements, report the specific failure and use an authorized available route;
do not describe an untested target route as operational or change the pin without recording the choice.

Keep provider charges and any self-hosted GPU/storage commitment inside the existing task budget;
check current pricing and retain settled cost plus outstanding commitments. Existing typical asset
cost examples assume their stated reused clips and do not include new motion-generation charges.
A successful prediction is not proof that retargeting or game export works.

### Cost and useful output

The [source proof](../../../art-direction/studies/2026-11-05-kimodo-api-test/README.md) records
36.164281869 processing seconds and an estimated **$0.035260174822275** at the published
[L40S rate](https://replicate.com/pricing) of $0.000975/second; no cash invoice was observed.
The [model page](https://replicate.com/sprited/kimodo) currently estimates $0.015/run. Both that
figure and the earlier $0.0076 are variable typical estimates. Public-model setup/idle time is
free under [Replicate's billing rules](https://replicate.com/docs/topics/billing); record queue/wall
time separately from processing and do not buy warm-up jobs or a dedicated deployment for occasional use.

Keep the tested baseline: one sample, 100 steps, postprocessing, BVH, metadata and a review preview.
RP uses the larger training corpus and NVIDIA recommends it for motion generation; SEED
is not a demonstrated cost optimization. [Model selection](https://github.com/nv-tlabs/kimodo).
Request alternatives deliberately: `sample_index` selects a preview/FBX sample, not how many
BVH samples are generated or charged. A one-sample preview does not review a whole batch.

**Optional experiments, not defaults:** compare 50 versus 100 steps, or separately compare
`preview=false` with local preview rendering. NVIDIA documents a [step-count quality/speed tradeoff](https://research.nvidia.com/labs/sil/projects/kimodo/docs/user_guide/configuration.html);
the host exposes a [preview switch](https://replicate.com/sprited/kimodo/readme), but neither saving
has been measured here. Hold prompt, seed, model, duration and other controls fixed; vary one
setting at a time and retain both outputs. Compare processing time/cost, complete review time,
action fidelity, feet/contacts and correction effort on the target rig. Repeat matched pairs if host
timing noise could change the conclusion. Keep metadata enabled;
the HTML viewer comes bundled with it. Promote a setting only when useful output is cheaper
without failing those checks; halve neither the cost estimate nor the task reservation just
because the step count halves. Judge value by total spend and correction time per accepted clip,
including rejected candidates. These comparisons are optional within AF16, not extra release gates.

Record model/code rights separately from the source motion and conditioning data. In particular,
MotionBricks' bundled BONES example motions are for nonproduction use; exclude them from shipped
assets and production motion sources. Preserve the applicable terms and the rights to the actual
inputs/output with the study. The research record holds the detailed license evidence.

## Rigging and clips

This stage supplies a needed rig and may include a useful library clip. For an already rigged model,
start with [Animation authoring](animation.md); do not rerig it to reach the new human-motion default.

**3D Rigging** (`3d_rigging`) rigs a humanoid at a given height and adds one library clip. Measured on five people on 2026-10-31:

```sh
URL=<the picked candidate job's result_url>; H=<height in metres from the brief>
higgsfield generate create 3d_rigging --model_url "$URL" --height_meters "$H" \
  --enable_animation true --animation_action_id 0 --wait --json     # Idle
higgsfield generate create 3d_rigging --model_url "$URL" --height_meters "$H" \
  --enable_animation true --animation_action_id 14 --wait --json    # Run_02
```

- **Input:** a GLB at a URL Higgsfield can fetch, in practice a candidate job's own `result_url`, because the CLI cannot upload models ([limits](#higgsfield)). So the **raw** candidate is rigged. Preserve its bindings for weight-safe cleanup; necessary topology or binding repairs require the supported local route in [Step 7](3d-models.md#step-7--clean-and-normalize-in-blender), or remain blocked.
- **Facing:** the model must face the front (glTF +Z) **before** rigging. The rigger places the skeleton assuming that facing: a Tripo model turned sideways came back with its arm bones running through the chest. Turning the model afterwards cannot repair it. Meshy candidates face the front as delivered.
- **Format:** an FBX is refused (the job fails and is refunded); Tripo returns FBX when `--quad true` ([image to 3D](#image-to-3d)).
- **Output:** one GLB at the requested height with feet at 0, a 24-bone humanoid skeleton (root `Hips`, at most 4 influences) inside an armature scaled 0.01, and exactly the one requested clip, keyed at 30 fps and named like `Armature|Idle|baselayer`. A second job on the same model gives the same 24 bones with slightly different joint placement: 3–7 mm on average, but up to 6 cm at a knee hidden by a long skirt. Each job costs 8 credits.
- **Combine and name the clips** with [`art-tool.py clips`](3d-models.md#step-9--make-the-clips), which gives the game its `Idle` and `Run`.
- **Library IDs used:** `Idle` 0 (4.0 s loop) and `Run_02` 14 (0.7 s loop, already in place: about 1 cm of net travel). `Idle` 0 is not a calm stance: it bends the knees, leans the body about 8° forward with the head nodded 13°, and turns the hips up to 80° and the chest 85° within the loop; `Idle_02` 11 is calm but holds the pelvis turned 23°. The cast's `Idle` is therefore authored, `k01` in the [character fixes study](../../../art-direction/studies/2026-11-03-character-fixes/README.md#stance); a rigging job still needs one clip, and `Idle` 0 serves. The [character motion study](../../../art-direction/studies/2026-10-31-character-motion/README.md) tried `Casual_Walk` 30 and `walking_2` 566 and gave the cast `walking_2` as its `Walk`; it travels forward, so it takes `--stride Walk`. A new rig gets these clips from that study's files with `clips` instead of a rigging job per clip. Browse others in the [animation library](https://docs.meshy.ai/en/api/animation-library) (about 680 humanoid clips) and record the ID used.
- **Requirements** from Meshy: a textured two-legged humanoid with clear limbs, at most 380,000 triangles; no animals ([Meshy rigging](https://docs.meshy.ai/en/api/rigging), checked 2026-10-31).
- **Long garments:** automatic weights bind long skirts and cloaks to the legs, so they split with each stride. Check them in the run and plan a fix for such characters ([skinning checks](3d-models.md#skinning-checks)).
- **Fallbacks** when a model cannot be rigged this way: rig in the generation call (`--enable_rigging true --rigging_height_meters H`, Meshy candidates only), Mixamo or AccuRIG (manual, opt-in), or a rig built in Blender.
- **Direct Meshy** (opt-in) merges up to 10 clips per request.
- **Nonhumans:** Blender's bundled Rigify (0.6.10 in Blender 5.2.2; enable it first, [Blender](#blender)) includes basic quadruped, horse, cat, wolf, bird and shark templates. Fit one, generate the rig, then weight-paint; export deform bones only. A humanoid rig is never renamed onto an animal.
- **Retargeting** shared clips onto a different skeleton has no built-in one-click tool in Blender 5.2. Between humanoid rigs, `art-tool.py clips` retargets in world space ([tech design](../../projects/art-workflow-tech-design.md#44-clips-give-a-rig-the-clips-the-game-plays)): it moved Meshy's library clips onto the mercenary's differently oriented rig, and with a `--bones` map onto the MPFB family rig, whose bone names and rest pose differ. Non-humanoid skeletons need bone constraints in a small script or an opt-in add-on (the free Rokoko plugin, compatibility with 5.2 unverified, or the paid Auto-Rig Pro Remap). The [human-motion default](#human-motion-generation) and [shared procedure](animation.md) govern missing motion; this existing library route remains usable for suitable clips.

## OpenAI Images API

Direct GPT Image 2.5 generation and editing, used by the [direct-method study](../../../art-direction/studies/2026-10-18-interface-direct-method/README.md). It needs an API key in the shell environment that Developer has authorized for art work; the game's AI key is not automatically authorized for art. Set the model, size, quality and background explicitly, and send references through the edit endpoint for views. Keep each prompt and the exact returned model ID in the record ([image generation guide](https://platform.openai.com/docs/guides/image-generation)).

## Blender

The verified working recipe uses **Blender 5.2+ LTS** (for example `/Applications/Blender.app/Contents/MacOS/Blender` on macOS or the local Blender 5.2+ desktop install on Windows). Other environments must locate a compatible executable: the animation helper uses Blender 5 action slots and cannot run unchanged on Blender 4.3.2. Use the working version rather than adding a legacy compatibility path. Run scripts headless like the existing recipes:

```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --disable-autoexec \
  --offline-mode --python-exit-code 1 --python <script.py> -- <arguments>
```

- **Outputs:** scripts write only outside Git, through `external_output` in [`scripts/asset_workspace.py`](../../../scripts/asset_workspace.py); the [existing recipes](../../asset-workflow.md#run-the-existing-offline-recipes) show the pattern.
- **Built in:** factory startup enables the FBX, glTF (`.glb`/`.gltf`), USD (`.usd`/`.usdc`/`.usda`), and OBJ importers and exporters. **Rigify is bundled but off**: enable it first in a script with `bpy.ops.preferences.addon_enable(module="rigify")`.
- **Unreal Engine 5 FBX export settings (primary for skeletal meshes, morph targets, and clips):**

  ```python
  bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True,
      object_types={'ARMATURE', 'MESH'}, use_mesh_modifiers=True,
      mesh_smooth_type='FACE', use_tspace=True, add_leaf_bones=False,
      use_armature_deform_only=True, bake_anim=False,
      path_mode='COPY', embed_textures=True)
  ```

  - `mesh_smooth_type='FACE'` prevents Unreal's missing smoothing-group warning and preserves split-normal seams/lip returns.
  - `use_tspace=True` exports exact **`MikkTSpace` tangent space** for UE5 `BC5` normals, preventing specular shading seams on curved leather and forged steel. Triangulate only `>4`-gon faces beforehand because Blender's `MikkTSpace` exporter requires quads or triangles.
  - Assign distinct Principled BSDF base colors per material slot when final textures are wired in Unreal, because Interchange merges material slots that share identical placeholder material properties.
  - `add_leaf_bones=False` and `use_armature_deform_only=True` keep control/leaf bones out of Unreal skeletons.
  - When parenting meshes to a `0.01`-scaled Unreal armature in Blender, set `obj.matrix_parent_inverse = rig.matrix_world.inverted()` so exported meshes never scale `100×` or offset from the root, strip `.001` duplicate vertex-group suffixes on cloned helper meshes before joining/exporting, and use exact underscore morph-target names (`M050_F100`, purging stale hyphenated morph keys on re-import).
  - Set `bake_anim=False` when exporting modular bodies or wearables sharing Unreal's canonical `USkeleton` (clips live as independent `AnimSequence` assets); pass `bake_anim=True` when exporting standalone animation clips or monolithic animated characters.
  - Skin weights support up to **8 influences per vertex** (`vertex_group_limit_total(limit=8)`).

- **glTF 2.0 (`.glb`) export settings (portable PBR exchange and static drops):**

  ```python
  bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True,
      export_apply=True, export_animations=True, export_animation_mode='NLA_TRACKS',
      export_yup=True, export_skins=True, export_def_bones=True, export_force_sampling=True)
  ```

  - **Animated exports keep the source clip's frame rate** (for example, `30 fps` for Meshy's library so `0.7 s` loops are never truncated by Blender's `24 fps` default).

- **Modifier-driven garment fitting & guardrails:** Transfer wearable geometry and `4K → 2K` maps from cold-audited `Set B` Meshy 3D donors ([Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md), [Modular wardrobe](wardrobe.md)), run [`scripts/art/garment-fit.py`](../../../scripts/art/garment-fit.py) (`validate-body`, `validate-descriptor`, `fit`) for native `SURFACE_DEFORM`/`MESH_DEFORM`, penetrating-only `SHRINKWRAP`, and `DATA_TRANSFER` fitting, and run [`scripts/art/check-garment-scripts.py`](../../../scripts/art/check-garment-scripts.py) on any custom garment helper.
- **Useful repair and draping tools:** Outer-shell projection onto `4K` 3D donors (using archetype quad templates strictly as clean topology/UV carriers, never standalone hand-carved procedural garments), `Cloth` gravity simulation over watertight collision proxies, QuadriFlow remesh, Decimate (static props only—not deforming wearables), Merge by Distance, `SURFACE_DEFORM`, `MESH_DEFORM`, `SHRINKWRAP`, `DATA_TRANSFER`, and weight painting (avoid Voxel Remesh across primary armor plates or adjacent garment sleeves/openings, and never run `recalc_face_normals` blindly on open garment tubes).
- **Interactive work** in the Blender interface is fine for an artist; record repeatable fixes as scripts or replayable additive delta patches.
- **Interactive Blender MCP (`mcp-for-blender`, checked 2026-12-17):** Installed and enabled by Developer authorization on the Windows workstation for **live visual diagnosis, in-place RAM fix prototyping, X-ray rig/weight audits, interactive blockouts, and replayable last-5% surgical polish**—never as a replacement for deterministic headless `--background` builds, heavy `4K` bakes, or Cycles/UE5 acceptance renders.
  - **Pinned versions & local layout:** `mcp-for-blender 2.6.7` in an isolated Python `3.13` venv (`C:\dev\Art\Tools\mcp-for-blender\.venv\Scripts\mcp-for-blender.exe`), matched bundled addon `blender_mcp.py` (`v2.9`) enabled in **Blender 5.2.5 LTS** (`C:\dev\Art\Tools\blender-5.2.5-windows-x64\blender.exe`), registered globally in `~/.gemini/config/mcp_config.json` under server name `blender` on loopback `localhost:9876`.
  - **Privacy & safety locks:** `BLENDER_MCP_DISABLE_TELEMETRY=true`, `DISABLE_TELEMETRY=true`, `MCP_DISABLE_TELEMETRY=true`, `BLENDERMCP_NO_UPDATE_CHECK=1`, `telemetry_consent=False`, `bind_address='localhost'`, `allow_remote_connections=False`, and `auto_start_server=True`. The addon automatically skips `--background` headless runs (`PORT_9876_OPEN: False`), so unattended batch scripts remain completely unaffected.
  - **Operational rules, verified tool parameters, forbidden cloud tools, and anti-looping guardrails:** [Interactive Blender MCP workflow](blender-mcp.md).

## Unreal Engine 5

The native runtime and final look-dev consumer (`5.9` in `apps/unreal/OpenLegend.uproject` and `5.9.0` in `apps/unreal/tools/package.py`, Windows x64 DX12 and Apple Silicon Mac Metal):

- **Core native plugins for character & wardrobe production:** `Interchange`, `MetaHuman`, `MetaHumanSDK`, `InterchangeDNA`, `RigLogic`, `ChaosCloth`, `ChaosClothAsset`, `ChaosClothAssetDataflowNodes`, `ChaosClothAssetUsdDataflowNodes`, `ChaosOutfitAsset`, `Mutable`, `MutableClothing`, `MutableDataflow`, `HairStrands`, `HairStrandsMutable`, `IKRig`, `ControlRig`, `PythonScriptPlugin`, and `MovieRenderPipeline`. Enable only the plugins qualified for the active milestone in `OpenLegend.uproject` and `apps/unreal/tools/package.py`.
- **Interchange import:** Import `.fbx`, `.glb`/`.gltf`, and `.usd` through **Unreal Interchange** (`FBX` primary for skeletal meshes, morph targets, `MikkTSpace` tangents, and `AnimSequence` clips; `glTF` for portable static PBR drops; `USD` for complex assemblies and **Chaos Panel Cloth** 2D sewing patterns). Interchange converts Blender/server metres to Unreal centimetres (`1 m = 100 uu`) and right-handed to left-handed Z-up—verify scale, front orientation, mirror symmetry, `MikkTSpace` tangent continuity, and `Flip Green Channel` on OpenGL-baked normals right after import.
- **Geometry & LODs:** Author clean static props, rocks, and architecture ready for **Nanite**, while keeping conventional LOD fallbacks active because `apps/unreal/Config/DefaultEngine.ini` currently keeps Nanite (`r.Nanite.ProjectEnabled=False`), Lumen, Substrate, and Virtual Shadow Maps disabled in the live economical client profile (live-client adoption is gated under [Unreal art workflow](../unreal/art.md)). For skeletal characters and modular wearables (`80k–120k` assembled `LOD0`, `6k–15k` per individual modular wearable slot, or `30k–65k` summed across a multi-slot articulated hero armor suit), use Unreal's built-in **Skeletal Mesh LOD Reduction** with `bRemapMorphTargets=True` and `bLockEdges=True` to auto-generate `LOD1–LOD3` while preserving seam loops, material slots, skin weights, and live morph targets (`(M, F)`, `bodyCompression`, `stature_scale`).
- **Materials & Shaders (`UE 5.9` studio/target profile; verify Economical fallback):** Cook source textures to **`BC7`** (`BaseColor` sRGB, packed linear `ORM`, optional **RGB Material / Wear / Dye / Wetness Masks**—enforcing `sRGB=False` + `TC_MASKS` on programmatic linear `ORM`/Mask imports) and **`BC5`** (`TC_NORMALMAP`, `sRGB=False` 2-channel `MikkTSpace` `Normal`) with **Texture Streaming / Virtual Textures**. Route hero assets through shared **Substrate / Master Materials** (`MM_CharacterSkin` SSS, `MM_Eye`, `MM_Cloth` Cloth/Fuzz with **Used with Clothing** checked, single-lobe satin `MM_Leather`, `MM_Metal` with `Anisotropy = 0.0` default, `MM_Chainmail` Masked/POM with **Used with Clothing** checked, and **Groom / Anisotropic Hair**) using Blendable GBuffer as the cross-platform Windows DX12 / Apple Silicon Metal studio baseline (qualifying Substrate, VSM, and Adaptive GBuffer SM6 separately for the live client via `profilegpu` / `Unreal Insights`).
- **Modular characters, deformation, cloth & rigid armor:**
  - **Runtime modularization (`Mutable`):** Use **Unreal Mutable (`Customizable Object` + `MutableClothing`)** for dynamic runtime body morphing, `Skeletal Mesh Reshape`, `Clip Mesh With Mesh` occlusion, and runtime dye/wear. Configure `[Features]\nCustomizableObjectNumBoneInfluences=Eight` in `Config/DefaultMutable.ini` and enable `bEnableRealTimeMorphTargets=True`, `bEnable16BitBoneWeights=True`, and `bEnablePhysicsAssetMerge=True` on Customizable Objects (and recompile COs) so Mutable preserves 8-influence hero skinning, live morph targets, and merged `.phat` collision rather than truncating weights to 4; evaluate `Clip Mesh With Mesh` in neutral bind space before final morph/reshape evaluation so clipped borders never tear.
  - **Editor cloth fitting & runtime simulation (`ChaosOutfitAsset` / `ChaosClothAsset`):** Use **Chaos Cloth Asset** Dataflow Graphs (`USDImport` 2D panels or `BuildChaosClothAssetFromSkeletalMeshes`, `Transfer Skin Weights`, painted `MaxDistance` + geodesic LRA tethers, XPBD simulation, Level Set / Physics Asset collision, single-sided sim proxy driving the thick render mesh) for cloaks, skirts, and loose hems. Note that `ChaosOutfitAsset` parametric resizing cooks at editor time rather than executing dynamically at player runtime.
  - **Joint & rigid-plate secondary motion:** Pair clean 8-influence base skinning (full twist + 30 finger bones + RigLogic face, with GPU SkinCache `RecomputeTangents` on `LOD0` body skin and `CopyPoseFromMesh` / `LeaderPoseComponent` synchronizing Head and garments to `Body`'s post-RBF pose) with **Pose-Space RBF (`Pose Driver`)** joint correctives, **`Rigid Body AnimNode (RBAN)`** colliding against the Physics Asset (`.phat` capsules scaled with build fullness) for articulated rigid armor (`pauldrons`, `fauld lames`, `tassets`), and **`AnimDynamics`** for small hanging straps, belt tails, tassels, and pendants. Share animations cleanly across skeletons via **IK Retargeter / Control Rig** (`AnimSequence` assets decoupled from modular garment/body meshes).
- **Unattended editor automation & calibrated dual-tier look-dev capture:** Run headless `UnrealEditor-Cmd` / `UnrealEditor.exe` Python scripts inside `apps/unreal` (`lookdev_capture.py`, or permissioned local UE 5.9 Editor MCP, never packaged in player builds) to batch-import assets, verify budgets/textures, capture neutral studio review boards in `/Game/LookDev/L_CharacterStudio` under **both Lumen hero look-dev lighting (daylight, shade, warm firelight) and the active economical `DefaultEngine.ini` client renderer profile**, and profile frame time via **Unreal Insights**:
  - **Telephoto portrait lens (`0` wide-angle fisheye):** Capture with a `12°–16°` horizontal FOV (`~100–135 mm` focal length equivalent)—never a `35°` wide-angle camera close to the body, which bulges chests/bellies and distorts `1:1` close-ups.
  - **Unobstructed `200 m` Lumen `SkyLight` reflections:** Never enclose actors inside an opaque `< 200 m` backdrop dome that blocks Lumen's `200 m` reflection rays from reaching `SkyLight` softboxes and dark negative fill; keep camera backdrops invisible to Lumen GI/Reflections.
  - **Camera-relative turnaround rig, locked exposure & VSM:** Rotate a 3-point key/fill/rim rig with camera yaw (so **true `90°` `Side`** and `Back` views receive identical directional form modeling rather than back-lit shadow), clamp `AutoExposure` (`min=max=1.0`, `EV=0`, `Vignette=0` so dark armor and pale clay never auto-expose differently), and enable **Virtual Shadow Maps (`r.Shadow.Virtual.Enable=1`)** (`ShadowBias ~0.25–0.35`, `ShadowSlopeBias ~0.65` to avoid concentric VSM self-shadow bands).
  - **Separate raking bare-clay lighting from PBR studio HDRI lighting:** Use a tight shadow-casting key (`~1.5°` source angle + contact shadows) and suppressed SkyLight/fill (`~0.32–0.40`, `0` shadowless flood lights) for bare clay so `2–8 mm` creases cast crisp shadows; for PBR skin, leather, and steel, bind a neutral color-unbiased studio HDRI cubemap on `SkyLight` with broad softbox lobes, dark negative-fill flanks, and neutral grey floor bounce (`~0.18–0.22`, never pitch-black `≤ 0.06` void under downward bevels) so `Metallic ≈ 0.9` steel and satin leather read with crisp depth rather than flat grey wash or blown-out hotspots.
  - **Calibrate UE5 shaders against Cycles before judging assets:** Match neutral `18%` grey/color response, `(1.0, 1.0, 1.0)` default skin/eye tints, and Subsurface Profile scatter radius side-by-side against the neutral Blender Cycles baseline first so engine shader or view-transform differences are never misdiagnosed as asset flaws.
  - **Headless capture hygiene & `try/finally` shutdown:** Enforce synchronous SM6 shader compilation before capture, stage at most one Groom-wearing actor in-frustum per shot (preventing `HairStrands` visibility pool drops), capture at **`2x` supersampled resolution (`FXAA` off → Lanczos downsample)** for razor-sharp `1:1` crops, launch through bounded wrappers (`apps/unreal/tools/studio_common.py`), and wrap `-ExecCmds=py ...` tick-loop scripts in `try`/`finally` calling `unreal.SystemLibrary.quit_editor()` so unhandled exceptions never leave `UnrealEditor-Cmd` hanging. Keep `.uasset`/`.ubulk` binaries and caches outside Git.

## Claude Design

The project's choice for interface composition, typography and design systems ([editable composition](profiles.md#editable-composition)). It runs under Developer's claude.ai plan. Give it the focused brief, real content, captures, component constraints and the contender's artwork. Retrieve editable exports and review images; a canvas link is navigation, not the archive. Check a running round about every 4 minutes.

## Midjourney

Manual only: its terms forbid automated access. Developer runs it themselves when they want it; agents prepare prompts with the [prompting guide](../../../art-direction/midjourney/README.md) and receive the images back as references. Record the version and parameters he used.

## Library sources

Start with the approved depiction, compatible parts and [acquired sources](../../../art-direction/assets/source-study/README.md). Check the [current direction and rights](../../../art-direction/decisions.md#current-visual-requirements) before reusing a study. Past ratings, `inGame` flags and paid listings do not establish approval.

Search the [library](../../../apps/client/src/props/art-library/catalog.json) and [survey](../../../apps/client/src/props/art-survey/catalog.json) by subject or label. For example, from the repository root with `jq`, list matching models with their files and source pages or credits.

```sh
jq -r '.sources as $s | .items[] | select(.kind == "model" and ((.subject + " " + .label) | test("berry bush"; "i"))) | [.label, .file, (.credit // $s[.source].page)] | @tsv' apps/client/src/props/art-{library,survey}/catalog.json
```

Check the exact path with [`pnpm assets inspect --index FILE --path PATH`](../../asset-workflow.md#start-and-select-a-small-scope). Use `assets/locks/development.json` for runtime exports, `assets/locks/studies.json` for studies or the published bundle index for editable originals. If the path is missing, locate a published revision before [working on a copy](../../asset-workflow.md#edit-or-generate-art). See the [berry bush example](../unreal/art.md#follow-one-asset-through-the-cook) for the packaged player.

For gaps, try [Poly Haven](https://polyhaven.com/license) for scans and materials or [Fab](https://dev.epicgames.com/documentation/en-us/fab/purchasing-and-downloading-assets-in-fab) filtered by fit and usable formats, including Fab Standard for permitted private prototypes. Compare fit, required states and adaptation effort against making the piece. Native Unreal/Fab meshes and textures can be evaluated directly in Unreal Engine 5 after rights verification, keeping any third-party executable Blueprints or native plugins quarantined outside untrusted asset intake, and fitting purchased garments through [Modular wardrobe](wardrobe.md). For browser use prefer portable models and textures. Unreal shaders, Blueprints and plugins cannot transfer directly. For a search alone, report the best matches, links, availability, rights and likely repair work without acquiring anything.

The [prototype sourcing decision](../../../art-direction/decisions.md#current-visual-requirements) does not restrict discovery and permitted private evaluation to CC0 or CC BY. Free or [Fab Standard](../../../art-direction/research/3d-pixel-worlds/tool-and-license-notes.md#marketplace-and-metahuman-licensing) alone does not qualify for individually downloadable public files or creator redistribution. Verify each dependency and preserve attribution, license, changes and provenance. Existing share-alike derivatives retain their licenses. Record game use, raw redistribution, creator reuse and [generator permission](../../../art-direction/research/3d-pixel-worlds/tool-and-license-notes.md#ai-reference-permission) separately. Check the actual terms and any “Allows usage with AI” field. “Generated with AI” describes creation. Keep reference-only material out of production inputs. The [reference experiment](../../../art-direction/research/3d-pixel-worlds/generative-pipeline.md#expand-a-style-beyond-a-source-collection) uses the existing concept, model and preparation stages. No marketplace is selected by default.

## Other platforms (opt-in)

These need an account, key or manual step that is not set up. Use one only when Developer names it and provides access. Prices were checked 2026-10-31 and are vendor claims.

| Platform                 | What it adds                                                                                                                                                                                                    | Cost and notes                                                                                                              |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Meshy (direct API)       | Model choice (`meshy-7.1`, Smart Topology `meshy-t2.5`), 4K geometry, 8K textures, image enhancement off, chosen formats, up to 10 clips per request, text-to-motion for bipeds                                 | Paid plan required for a key; textured multi-image about 30 credits (about $0.38–0.60 by plan); rig 5, clip 3               |
| Tripo (direct API)       | Part segmentation and rig types for biped, quadruped, avian, serpentine and more, with engine skeleton presets (P2 native-quad generation is also on Higgsfield as `tripo_p2_image_to_3d`, about 34–40 credits) | 1 credit = $0.01; H3.1 multiview 20–50 credits; rig 25, retarget 10 per clip                                                |
| fal.ai                   | One key for many models: Hunyuan3D v3.1 Pro (up to 8 views), TRELLIS.2 (MIT), Rodin Gen-2.5, Meshy 7.1, Tripo, Nano Banana, FLUX.2, Hunyuan Motion                                                              | Pay per call, e.g. Hunyuan3D v3.1 $0.375, TRELLIS.2 $0.25–0.35, Rodin $0.40, Meshy 7.1 textured $1.20, Hunyuan Motion $0.08 |
| Mixamo                   | Automatic humanoid rigging and a large human motion library                                                                                                                                                     | Free with Developer's Adobe sign-in, manual in a browser, no API, humanoid only; record its terms                           |
| AccuRIG 2.0              | Free automatic biped rigging with engine presets                                                                                                                                                                | Desktop app with an ActorCore account; its motions are licensed separately                                                  |
| Cascadeur                | Physics-assisted keyframing, retargeting, quadruped autoposing on higher plans                                                                                                                                  | Indie about $8–19 a month; free tier exports only its own format                                                            |
| Uthana                   | Human text-to-motion and automatic rigging                                                                                                                                                                      | Pay as you go, about $0.02–0.10 per second of motion                                                                        |
| Marvelous Designer / CLO | Industry-standard 2D sewing-pattern cloth tailoring and physics draping with direct USD 2D panel export into Unreal **Chaos Panel Cloth** (`USDImport`)                                                         | Paid subscription (opt-in); Blender `Cloth` with sewing springs remains the zero-cost default                               |

[OD2](../../projects/art-workflow-feature-spec.md#od2--a-second-3d-provider) records whether any of these should join the defaults.
