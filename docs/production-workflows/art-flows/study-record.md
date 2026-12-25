# Study record and handoff

Use one record at `art-direction/studies/<study-id>/README.md` ([naming](README.md#7-working-files-ids-and-records)) and link it from the [study index](../../../art-direction/studies/README.md). Adapt the outline below and omit fields that do not apply. Exact asset inventories stay in the existing storage catalogs and indexes; the record links them rather than inventing another schema.

The record holds current state, not a diary: replace stale lines as the study moves on, and keep the Human Developer's decisions and words.

## Record outline

### State

One line: the current stage and what is true now, using the separate facts **created**, **checked for the named consumer**, **archived**, **owner-selected** and **integrated**. For example: _"Stage 5. m02 owner-selected; f01 exported and checked; not archived; not integrated."_

### Brief

- **Purpose:** the subject, the play moment it serves, what someone should notice, understand or enjoy, and the requested finish and quality. Name the visible result that would answer this request; a focused repair can name its defect, and beauty need not supply a mechanical advantage.
- **Settings:** profile, finish, quality (simple or full path) and any step options, fidelity with its locks and free areas, tools (preset and any per-stage overrides), candidate counts, selection authority, stop point and budget.
- **Look:** what the [current art direction](README.md#3-read-the-look-from-the-art-direction) requires for this subject: target and rejects, proportion and scale rules, production notes, review conditions. Link the owners rather than copying long passages.
- **Game facts:** real size in metres, handedness and carried things, supported actions, the visible states the simulation records, and the consumer that will use the files. Link each fact's owner.
- **Model and motion:** for models and animation, the resolved rig or target, the exact clip list, the material choice and the output format; for finalization, the selected prototype or source and the required improvements. Link existing source and export settings instead of copying them.
- **Signature:** for a person or creature, the two or three features that must identify it at play distance. This is a recognition summary, not a substitute for the full visual references and component construction requirements.
- **References:** each exact retained reference with its original source or filename, role, rights, and whether it may be uploaded to a generator.
- **Required outputs** and the [play checks](profiles.md#play-checks) that apply.
- **Plan line** as stated before spending.

### Candidates

| ID  | Stage and parent      | Direction and useful differences | Exact preview and source references                | Coverage and limits                       | Selection                                       |
| --- | --------------------- | -------------------------------- | -------------------------------------------------- | ----------------------------------------- | ----------------------------------------------- |
| m02 | Model, from v01 (c03) | Short description                | Verified manifest/revision and durable access path | What actually exists and what was checked | Unselected, agent-recommended or owner-selected |

Keep every candidate, including rejected ones. Do not renumber after one is dropped; a revision gets a new ID naming its parent. Keep provider filenames and job IDs. For comparisons, record the shared inputs once and link both routes' results.

### Decisions

One line per decision point (A direction, B candidate, C acceptance) and per consequential correction: the date, what was chosen or sent back, by whom, and the Human Developer's words when they gave them.

### Interpretations

Each consequential judgment the workflow made rather than copied: which view was canonical when views disagreed, how a hidden surface was invented, the chosen body and rig family, material interpretations, simplifications made for budget or readability. Under `exact`, list every remaining visible difference from the source.

### Construction and sources

For an adjustable person or reusable wearable, attach the [parts procedure](people.md) records: pinned `activeBodyFamily` validation receipt (`people.validate_body_family()`), exact family/fit revisions, stated and inferred measurements, resolved controls, concept and part selections, separate initial-outfit recipe, `bodyCompression` targets, `hiddenRegions` / Mutable Clip Mesh and layer coverage, `garment-fit.py` / `check-garment-scripts.py` results, final-target motion and Unreal Engine 5 look-dev checks, reuse on a different body, missed fits, and corrections. Preserve approved assets through the release owner.

Available sources, actual exchange formats (`FBX`/`GLB`/`USD`), cooked Unreal Engine 5 target assets, dimensions or height, `LOD0` triangle counts (or Nanite flag), texture/Master Material assignments, joints/influences, Chaos Cloth/Pose Driver assets, clips, and assembly or playback information, with editing limits. For production, name the consumer and the applicable [package contract](production.md#1-define-the-package-before-finishing), linking the catalogs and manifests for exact inventory. For an AF07 handoff trial involving a fitted part or focused repair, add only missing parent/target body/rig references, attachment/fit assumptions, the changed dependency and preserved parts/materials/clips. Link existing reports/catalog facts instead of transcribing them. Additional [handoff/check detail](../../projects/art-workflow-tech-design.md#isolated-workflow-experiments) is an unqualified AF07 experiment; record only applicable missing or changed assumptions.

For a UI kit with sliced raster parts, record fixed corners, repeated edges, joins, accents, text-safe regions and demonstrated states; record tiling or clean alpha only after checking the actual exported bytes. For native CSS or vector UI, record the tokens and components instead.

Keep prompts and recipes, input revisions, the exact tool, model, mode and settings, and repeatable scripts. Separate observed metadata from inference. Proprietary or private source payloads and receipts stay in their permitted external locations; credentials never enter Git. A reconstructed layer is never described as an original layered source.

For animation, record required, retained and new clips; the unchanged target model/rig revision;
conversion/bone-map revision and settings; root/loop policy, contact corrections and timing review;
retained-clip coverage and measured gait facts; and exact editable/final target references.
Each hosted source job keeps one preserved `request.json` and `receipt.json` under the
[source-record contract](../../projects/art-workflow-tech-design.md#112-input-output-and-record-contract).
Link these for submitted provider/model settings, job recovery and the cost reservation; actual charges remain in the study’s cost record. Keep inspected source
skeleton/format/units/axes/time basis and input/output rights with the shared source inventory;
multiple target candidates reuse that source without copying its receipt or counting its charge
twice. Link existing source/target qualification or identify the missing check. A successful
provider job is not a qualified target export. See [Animation authoring](animation.md) for the procedure.

### Review and remaining gaps

Observed strengths and defects, fit with the brief and look, play-check results, critique findings and what was fixed. Link the source/current comparisons and name remaining anatomical, construction, surface and source-to-export losses separately. Slider/handle counts and render counts do not establish likeness. For production checks, name the export revision, tool or viewer, and conditions. Keep visual judgment, export checks and runtime evidence distinct. For an AF07 handoff/check trial, name the affected checks repeated under the [repair map](../assets-and-animation.md#repair-map-and-downstream-effects) and the prior evidence that remains valid.

**Cost:** balance before and after each paid batch, exact model IDs, request counts, dollar values (with the conversion used) and the running task total; mark unknowns. Note use of the Human Developer's plan quotas (for example Claude Design) and his manual involvement.

**Effort (for a production proof or method comparison):** hands-on work, provider wait/run time, meaningful repair passes and total elapsed time. Separate estimates from observations and do not add overlapping waits as though they were sequential labour. One successful character does not establish the cost of a varied, compatible population. Routine focused edits need no timing study.

### Resume

The exact candidate or revision, available files, open decision and next stage. While a batch runs: its job IDs, status and committed cost, so a new thread recovers them before submitting anything new. The exact S3 references of every uploaded file, and how to fetch them into a working folder through existing tooling. Use the [shared helper](../../research/README.md#archive-study-evidence) to retain local evidence. Local copies are caches, not records. A temporary path can help find unsaved work but is never the archive, and expiring signed URLs are never stored.

## Final message from a run

Give the Human Developer the comparison sheet or direct previews, candidate IDs, a short recommendation when useful, the cost, genuine gaps, and **one commit-pinned study record link** that a new thread can resume from. A local commit alone does not make a reachable link: push under existing authorization, or say plainly that the link is local only. For a two-route comparison, return one shared index link when a coordinator owns it; otherwise each route's record link.

If publication is incomplete, say "not yet archived" and name the preserved working files and the access blocker. A study-only request ends with the saved study; selecting or implementing it is a separate requested continuation.
