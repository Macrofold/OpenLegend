# 01 · From zero to a finished playable slice

[Research index](README.md)

## The beginner's sequence

| Learn by doing | Why it comes first | You're done when |
| --- | --- | --- |
| Camera, transforms, units, grid snapping, normals and pivots | Bad scale or facing poisons every later comparison. Blender, catalog and UE may use different units and handedness. | A door, step, person, mug and crate agree in size; reimport preserves placement and opening direction. |
| Greybox with a real character capsule and camera | A pretty set cannot rescue a narrow corner, bad slope or buried doorway. | Walk a route, turn, approach a seated NPC, open a door, place a component and take the reverse route. |
| PBR materials, texture color spaces, material instance parameters and exposure | Lighting cannot behave correctly if shadows live in base color or data maps are read as color. | In day and firelight, stone, wet wood, skin, wool and metal remain distinct without changing assets or exposure per shot. |
| Import, reimport, collision, LODs, package and measure | Editor success is not player success. Fix the path on one boring asset before building a batch. | The same selected revision appears in a full-art package; log, appearance, interaction and credits agree. |
| Skeleton, weights, retarget, contacts and animation state | Rigging, character identity and animation quality are different jobs. | Idle, walk, run, slow turn, stop and pick up match body size; clips don't slide, pop or lose held items. |
| Layout, landscape and procedural scattering | Rules amplify art direction and errors alike. Learn intentional hand placement first. | A revised slope or path regenerates the same seed without burying a landmark, door or gameplay resource. |

Start with Blender for editing and Unreal for assembly/preview; add tools only for a bottleneck. Epic's [Interchange guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine) explains import pipelines and [Game Animation Sample](https://dev.epicgames.com/documentation/unreal-engine/game-animation-sample-project-in-unreal-engine) is a learning fixture, not a project template. Open Legend's [Unreal art handoff](../../docs/production-workflows/unreal/art.md) describes the actual full-art path. Don't restart it as a new blank Unreal project.

## Production ladder

| Gate | Deliverable / owner hat | Exit signal |
| --- | --- | --- |
| A · Define | Art director: 8–15 curated references with one job each; palette, natural proportions, finish hierarchy, prohibited looks and three style hypotheses. | Can explain why the same field looks inviting at dawn and ominous after a storm without changing the world's rules. |
| B · Block | Level designer: use existing route or a small threshold-to-shelter walk. Block slope, ford, route choice, camera-height steps, door and ground contact with metrics. | Route works before detailed art. Keep reverse approach, indoor exposure and player-made change in the test. |
| C · Assemble | Environment artist: source a coherent structure kit, two reusable surfaces, terrain accents, one focal tree and low foliage. Make one crafted object; harmonize the family against a known neutral reference. | One recognizable ordinary place, not a pack showcase. Full-art package matches selection; no placeholder accidentally becomes a locked dependency. |
| D · Act | Character/animator: stable motion base, one ordinary body/outfit, one close interaction, expressive worker reaction, equipped and unequipped cases. | Review gameplay and near camera; no obvious contact or frame pacing failure. Compare against the existing Peacock quality reference, not a rejected body. |
| E · Grade and qualify | Lighting/technical artist: compare looks under stable day, dusk, firelight and rain; measure platform bottlenecks. | Mike picks presentation or requests one targeted rerun. Keep exact captures, config, route, seed and asset revisions. |
| F · Repeat | Producer: add a second materially different location using the same process (e.g. dry ridge workshop vs damp riverside inn). | Shared kit really is reusable; second site has its own silhouette and activity. Only then quote production throughput. |

These are sequencing gates, not commitments in elapsed days. A rough personal planning envelope for a **tiny** slice is one to two sessions of orientation/greybox, several sessions of kit/material tuning and package checks, and separately scheduled character and animation work that can dominate. Stop each lane at its first validated result. The first few accepted assets are deliberately slow because they pay for pipeline discovery; the second comparable asset tests reuse. Don't buy a bundle suite, add Houdini and redesign the renderer before seeing the first route.

### First 10 reusable pieces

Ground family (soil/mud/gravel); stone family and spill; broadleaf hero tree and smaller companions; grass/fern field with exclusion masks; timber wall/opening set; floor and ramp/stair family; door with usable states; shelter/hearth and fire light; worker with plain outfitting and gait; distinct usable carried prop. Add roof, bread, signage, ambience and domesticated animals only to solve visible gaps. Pack pieces can represent several categories but their pivots/materials/replacement scope matter more than raw count.

## A small team's work split

- **Mike / art direction:** choose the interpretation, review one comparison at a time, decide silhouette/appeal and unacceptable compromises. Never review from a contact sheet alone.
- **Generalist environment/technical art:** assembly, material family, modular grid, collision, lighting staging and repeatability. Highest leverage specialist hire or contractor if this lane repeatedly stalls.
- **Character and motion specialist:** anatomy, garment fitting, animation polish, face and contact. Hire for bottleneck/hero passes; avoid outsourcing a huge catalogue before fixing the fit tests.
- **Agent/automation:** enumerate sources, record evidence, export and validate repeats, generate candidates, assemble review, diff settings and detect obvious errors. Humans own shape, likeness, craft, meaningful action and final taste.
- **Gameplay/engine:** approves required body/environment state and platform contracts. Artists can suggest new cues or interactions without declaring them canonical from look alone.

## Lane selection and economics

Use four asset classes: **background/decor**, **repeated usable**, **high-impact/close**, **system kit**. Library/scans tend to win decor; tune recurring assets once well; hand-finish high-impact faces and props; build kit semantics parametrically. Ask what the player sees at distance, touches or changes before specifying density. Calculate cost per accepted asset = (source spend + all artist and cleanup time at chosen rate + all rejections/retries + integration/qualification time)/accepted assets, separately by family. Preserve dependencies and planned replacement costs; for a kit add seam repair times and hours saved per building. Do not price a full world from one lucky generation or divide by previews.

**Intake flow:** brief and source comparison → neutral turntable/reference → inspect geometry/rig/textures → normalize and fit → collisions/anchors/variants/LODs → register immutable revisions through existing workflow → full-art cook → in-play comparison and signoff. Use source naming that survives reimport; never rename authoritative world IDs to match a marketplace filename. Keep editable work and study media outside Git, source and metadata in existing owners. Have a replacement path for provisional assets, separately track permission before unbundled hosting, and keep temporary evaluation out of public asset locks.

See the [qualification ledger](08-coverage-and-qualification.md) for validation templates; [the AI chapter](07-ai-production.md) for candidate ordering and stop rules.
