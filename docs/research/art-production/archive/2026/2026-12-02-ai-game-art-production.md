# AI game art: production methods behind seven demonstrations

**Research date:** December 2, 2026. **Scope:** the seven supplied video links, five attached transcripts and two inline transcripts, followed into creator posts, public code, development resources and official technical documentation. This is a completed desk study, with source limits below; none of these games was executed or independently performance-tested.

The useful finding is that attractive AI-assisted games use several production routes: generated or sourced models, procedural geometry and textures, deliberate material/light treatment, and repeated correction of the assembled result. These cases add concrete evidence to Open Legend's existing workflows. They do not select a new art direction, engine, provider, asset library or implementation programme. The [Hinomori study](../../../agent-workflows/archive/2026/2026-12-02-hinomori-production.md) retains the earlier animation, sound and playtesting findings.

## What the supplied examples actually establish

### Saltline — procedural art, with a version boundary

Code Bear's [video][V3] concerns Felix Rieseberg's **Saltline**, a short browser shooter in a rainy container port. The public mirror attributes the original run to one prompt and eight hours, with about $550 of API-equivalent usage; these are reported figures. The mirror bundles Three.js and requests Google Fonts. “No imported model files” describes the method more accurately than “no models” or “no dependencies.” [S1]

A targeted inspection of the mirror at commit `09c51774cd77aad750bd2d6c42af2b1020cb668d`, `index.html` blob `bf729595a06ffbd278b7e2aa6485d495e06fd0a9`, found code-created canvases/textures, material atlases, rain response based on surface orientation, puddle masks, tone mapping, generated fingers and weapon-grip parameters. This supports the procedural-production claim for that source, not the entire claimed development history. [S2]

BrowserGaming reports that the artifact's title screen distinguishes the original run from two later hours of weapon, audio and gameplay improvements. That secondary account raises a revision question; it does not establish which version the mirror contains. A locally runnable copy cannot prove an untouched one-shot origin. The README's 445 million input tokens also differs from the transcript's 455 million; neither figure is an Open Legend cost estimate. [S1], [S3]

### Greymourn Castle — a visible target and mixed asset production

Meng To's [castle tutorial][V4] and creator thread describe **Greymourn Castle**: Seedream concepts, Tripo models, coded rigging/animation, Poly Haven assets, audio libraries and generated sound. The transcript calls the image tool “Cream”; the creator's writing identifies Seedream. His short top-level prompt sat above skills, references, additional prompts and substantial direction. The video is sponsored by Higgsfield. [S4]

The distinctive technique is to repaint a screenshot of the running game while preserving its camera, layout and pose, then use that picture to explain the desired lighting/material treatment. He also describes shuffled before/after comparisons judged by a fresh critic. His own account discloses scripted bot footage, repeated walk rejection and unfinished quality. The generated promotional video placing him inside the scene is a separate media output; it does not demonstrate runtime animation. [V4][S4]

The public Dream Loop and scoring instructions were inspected as sources, not installed. They provide concrete critique categories, but also contain pixel-matching, score-target, memory or test instructions that are not this repository's policy. [S5], [S6]

### World of Oldcraft: The Broken Sky — art direction made the visible difference

Stefan 3D AI's [Unreal experiment][V1] starts from concepts and specialist image/3D tools. The narration attributes the strongest visual improvement to specific feedback about palette, contrast, clouds, grass, flowers and composition. It also reports neck joins, weak spell effects, uneven mount motion and empty areas. Those failures show how effort concentrated on scenery can leave another part of the experience unfinished.

The creator's companion release identifies **World of Oldcraft: The Broken Sky**, milestone builds and a later pass adding login/hero screens. Its final counter is 12.66 billion tokens, beyond the headline target. The linked Windows builds are explicitly Development builds made and measured on an NVIDIA L4; their large archive was not downloaded. A world with bots and quests does not by itself establish production multiplayer, persistence or server capacity. [S7]

A related knight-production post makes the hidden finishing work tangible: separately referenced armor parts, fitting, retopology, texture baking and rigging after generation. Its finished character's reported triangle/bone counts are one creator's output, not our budgets. [S8]

### Excelsior — a mesh, an animation and a playable encounter are different deliverables

Stefan's [hero-shooter comparison][V6] gave two agents the same brief and pictures. The companion post names the game **Excelsior** and confirms three stages: six heroes, a flying ship and a bot match. It links reports, recordings and Windows builds, explicitly excluding Unity project sources. [S9]

The supplied transcript describes recognizable meshes with poor deformation, floating or poorly held weapons, confusing abilities and weak effects. The visually preferred level has invisible collision obstacles; the other build has more functioning interactions but weaker presentation. A polished model-written report did not settle any of those questions. The practical inference is to qualify one equipped, moving character and a traversable encounter before expanding the cast or scenery. Our existing asset and scene owners already do this. One subjective, intertwined experiment cannot establish a general model ranking.

### Unity/Blender recreations — references help breadth; ordinary play reveals omissions

The [Unity recreation video][V2] is attributed to Viral Echoes by indexed metadata, with Granny Chapter 2, GTA 6 and Hello Neighbor chapters matching the transcript. Direct video metadata and a dedicated public project/release were not recovered, so the outcomes remain creator-reported. [S10]

The account combines screenshot/video references, Unity/Blender access and specialized character generation. It also reports malformed movement, missing or static water, poor fit between characters and spaces, inconsistent detection, duplicated pursuers, crashes and exhausted credits. Familiar games supply much of the visual and interaction vocabulary in advance. The transferable method is concrete references plus editor access and immediate play feedback; recreating recognizable imagery does not establish an original design or permission to reuse its content.

### Max Blade's launch-day builds — small feedback details can help, while essentials still fail

The [launch compilation][V5] describes lawnmower, runner, platformer and **Sit With Her** horror prototypes alongside non-game experiments. Its strongest art examples connect an action to visible change: cut lawn strips, responsive gauges and props, and sound reinforcing motion. The same narration reports a blocked useful view, poor interface elements, freezes during jumps and a missing escape menu.

A creator post tied to this exact video separately describes the Unreal horror experiment. Do not assume every build in the compilation used the same engine, or substitute later lawnmower builds for the launch version. The exact launch sources and a reproducible SlopAnalysis scoring method were not found. The 9.xx ratings, audience reactions and spending figures remain attributed judgments and reports. [S11] The useful inference is that presentation can make an ordinary action rewarding, but usability and smooth continuation still need their own observation.

### Costa Verano — preserve the distinction between the original city and its expansion

The inline transcript calls the expanded game **Costa Verano**. The remaining [supplied video link][V7] had no reliable retrievable metadata; its pairing with that transcript is not independently established.

The original `heat.pplx.app` page identifies itself as **VICE '86**. Aravind Srinivas's launch post attributes it to Perplexity Teammate and describes a custom WebGL2 renderer and code-generated visual content. The post says its promotional film was rendered on a rented cloud GPU; that film is not an ordinary-client frame-rate measurement. [S12], [S13]

The expansion's creator, code and playable revision were not located. Its six cars, police roles, races, shader damage, procedural radio plus recorded DJ clips, agent counts, tests and three-hour turnaround remain **transcript-only claims**. Evidence for the original city does not validate the expansion.

Its useful design examples are specific: revise the rally car's body proportions to communicate its identity; preserve palm silhouettes at distance; connect police, races, cash, map and HUD through shared rules. Parallel additions need integration ownership. A compact file or code-generated asset still incurs loading and rendering work. The “empty city” criticism also does not make activities compulsory in every quiet place; Open Legend's [living-place brief](../../../../../art-direction/final-board/creative-brief.md#a-living-place-with-visible-causes) allows atmosphere and observation to be worthwhile.

## How the graphics work, and what transfers

### Shape, surface and light solve different problems

A **mesh** supplies the shape. A **texture** supplies image data used on that shape. A **material/shader** describes how the surface responds to light. Roughness controls the spread of reflections; normal maps alter the lighting response of small surface detail without supplying the corresponding outer silhouette. Vertex displacement is a separate operation that can move the rendered surface. [S14], [S15]

Saltline's code, for example, makes upward-facing surfaces wetter and treats vertical streaks differently. That is a reusable surface rule rather than a separately painted image for every object. Its hands are still constructed geometry with chosen poses. Neither example proves a general full-body character pipeline. [S2]

For Open Legend, a useful diagnosis separates wrong silhouette, noisy surface detail, wrong material response, poor light/composition and broken movement. Increasing texture resolution cannot fix a bad profile; regenerating a body is unnecessary when the problem is its material. The [production repair map](../../../../production-workflows/README.md#revise-the-responsible-source) already owns this distinction.

### Procedural art is useful where a controllable family exists

Code can build repeated windows, roof sections, pipes or vegetation arrangements; a specialist model or suitable source asset can supply a distinctive creature or character. Choosing between them depends on editable shape, animation, reuse and the accepted look. “All code” is an interesting production constraint, not a quality requirement.

Unreal material instances expose selected parameters of a shared material, allowing intentional variations without rebuilding each surface. Static parameter combinations can still create shader permutations. Shader-driven displacement also needs correct bounds and shadow treatment; it is not automatically cheap. [S16], [S17]

A shader can depict permitted wear or damage, but cannot decide Rust-owned collision, damage, weather or what an observer knows. Nor may generated scene dressing create harvestable objects or concealment by accident. Apply the existing [native landscape contract](../../../../features/unreal-player/landscapes-and-building.md) and [art release contract](../../../../features/unreal-player/art-and-agent-production.md); no custom renderer or new material framework follows from these demos.

### A generated statue needs a separate route to convincing movement

Rigging supplies bones; skinning determines how the surface follows them; animation supplies motion; contact adjustment fits a hand or foot to the actual situation. Epic's IK Rig documentation describes goals and solvers for the hands/feet and uneven-ground alignment. This helps explain why a plausible walk clip alone cannot guarantee a convincing grip or planted foot. [S18]

The knight example's **retopology** reorganizes the mesh, and **baking** transfers selected surface information into textures for a lighter representation. These are conditional finishing operations, not compulsory extra passes for an already usable model. Blender documents the bake mechanism; Tripo documents geometry-processing tasks that discard prior bindings/animation and therefore require rigging afterward. [S8], [S19], [S20]

Our [asset workflow](../../../../production-workflows/assets-and-animation.md), [3D production route](../../../../production-workflows/art-flows/3d-models.md) and [animation route](../../../../production-workflows/art-flows/animation.md) already cover source choice, separate parts, seams, grip, export and actual-game review. The demos supply examples of why those stages matter; they do not justify generating more characters before a representative one works.

## Feedback, economics and integration

**A repainted capture can explain a desired repair.** The castle method is useful when “make it better” is too vague: preserve the real scene's layout and use the proposed image to identify changes in value grouping, materials or atmosphere. Check that the edit did not invent an opening, light source or shape that conflicts with the actual scene. It remains a design target, not evidence of implemented behavior. Existing [scene inspection](../../../../production-workflows/scenes-and-interfaces.md#6-inspect-the-whole-moving-scene) and [comparative art review](../../lessons-needs-design.md#13-visual-inspection-must-be-broad-comparative-and-active) own the moving, matched-condition review.

**Independent critique can reduce self-approval; a score is still judgment.** Meng's before/after method offers a practical optional comparison tactic. Keep a stable question and ask for specific visible defects. A higher model score cannot establish good collision, meaningful choices, performance, or Mike's acceptance. Dream Loop itself includes frame-rate and stalled-progress exits; its literal pixel-matching and large-rebuild instructions still need filtering. No universal 4K capture, judge count, score threshold or autonomous iteration policy is adopted. [S5], [S6]

**Count the complete production route.** Short prompts can rely on large briefs, concepts, tools and later intervention. One initial human prompt can launch prolonged agent work. Input, cached input, output, subscription payments, API-equivalent estimates, machine rental, specialist generation and manual correction measure different things. The videos do not establish a studio-equivalent saving or a reliable Open Legend cost per finished feature. Use our existing [cost-reporting owner](../../../../../.agents/rules/verification.md#cost-reporting), not accumulated token counts, to assess actual work.

**Preserve whole-experience ownership.** The Costa account's shared cash/HUD rules and the Excelsior failures illustrate why independent contributions must meet in a working scene. Geometry, collision, animation, effects and UI must describe the same interaction. Existing [parallel-work guidance](../../../../production-workflows/README.md#parallel-work-with-shared-inputs) owns the handoffs. Source projects' automated test counts or private memories do not alter this repository's verification or shared-documentation policies.

**Slotbound supplies a useful released-game counterpoint.** The [G193 dossier](../../../../../archive/02-research/game-inspiration/dossiers/slotbound.md#production-and-iteration) distinguishes early generated visuals, purchased units, later human artwork and repeated play-driven revision. Its source update qualifies the demo-era “almost entirely AI” claim for the full release. It already owns the gameplay, reception and commercial research; no second dossier is needed.

## Integration disposition and evidence limits

The practical methods already have maintained owners: [representation and animation](../../../../production-workflows/assets-and-animation.md), [scenes/materials/light](../../../../production-workflows/scenes-and-interfaces.md), [native art integration](../../../../features/unreal-player/art-and-agent-production.md), and the [current art direction](../../../../../art-direction/decisions.md#current-direction-at-a-glance). Preserve grounded proportions, coherent surface treatment and real world causes. Neon, photographic rendering, copied commercial-game imagery and large empty maps are case attributes, not new project targets.

This study adds source evidence and the capture-to-target example. Slotbound's existing production section carries its specific attribution correction. No new implementation tasks, asset budgets, scoring programme, tool installation, engine upgrade or gameplay rules were warranted. Epic's linked 5.9 documentation is labeled Preview; the videos do not establish an upgrade need. [S21] Combat Fury's earlier rejection remains unchanged.

All supplied transcripts were read. External coverage includes creator release posts, a pinned source spot-check, published workflow files, developer comments and official mechanisms. Public build archives were identified but not downloaded; locked material was not bypassed. Social mirrors are identified below. Secondary reporting was used for reception/version questions, not as proof of technical implementation. The original Saltline run, the expanded Costa build, exact Max launch sources/scoring and some Unity prototype releases remain unverified. These limits qualify the conclusions; they create no speculative follow-up programme.

## Sources

The video links identify Mike's supplied accounts; the analysis uses his transcripts and does not claim independent viewing or invent timestamps. External resources were read, not installed or approved for production reuse.

- **Saltline:** [mirror README][S1]; [pinned source][S2]; [BrowserGaming revision account][S3]. The README links the original Felix Rieseberg post and artifact; the mirror is not independently certified as the untouched original.
- **Castle:** [Meng To's creator thread, retrieved through a social mirror][S4]; [Dream Loop Pro workflow][S5] (inspected blob `3c0ce433f5544d4172d4a8f5adc266dc50ef9a38`); [Meng's scoring workflow][S6] (blob `d39e063abc2ea37d20ece4de473383ca024037cc`). These are method evidence, not adopted instructions.
- **Engine prototypes:** [Broken Sky companion release][S7]; [related knight production account][S8]; [Excelsior companion release][S9]; [Unity video metadata mirror][S10]. Build/report archives were not inspected internally; the knight post includes a referral offer.
- **Other demonstrations:** [Max's creator post, social mirror][S11]; [original VICE '86 page][S12]; [Aravind's launch post, social mirror][S13]. No expansion-specific source was found for Costa Verano.
- **Technical mechanisms:** Epic on [physical material inputs][S14], [normal/vertex inputs][S15], [material instances][S16], [displacement bounds][S17] and [IK][S18]; Blender on [baking][S19]; Tripo on [rigging dependencies][S20]; Epic's [5.9 Preview notes][S21]. Check the actual project/tool version before implementation.

[V1]: https://www.youtube.com/watch?v=19bPFaUszM0&t=45s
[V2]: https://www.youtube.com/watch?v=_cyZyS1dOPU
[V3]: https://www.youtube.com/watch?v=BXpw7BtUgmo
[V4]: https://www.youtube.com/watch?v=znEcf7Mxt7U
[V5]: https://www.youtube.com/watch?v=XZoQ1lBZGDA
[V6]: https://www.youtube.com/watch?v=_BjMCeHFle0
[V7]: https://www.youtube.com/watch?v=DTrBOY6rvf4
[S1]: https://github.com/realcodebear/saltline-fable-5.2/blob/09c51774cd77aad750bd2d6c42af2b1020cb668d/README.md
[S2]: https://github.com/realcodebear/saltline-fable-5.2/blob/09c51774cd77aad750bd2d6c42af2b1020cb668d/index.html
[S3]: https://browsergaming.com/games/saltline/
[S4]: https://www.nitter.cf/MengTo/status/2121896861015658865
[S5]: https://github.com/achimala/dream-loop/blob/main/references/pro-mode/workflow.md
[S6]: https://github.com/MengTo/Skills/blob/main/agent-skills/workflow/workflow-score-to-target/SKILL.md
[S7]: https://www.patreon.com/Stefan3DAI/posts/claude-fable-5-2-176155691
[S8]: https://www.patreon.com/Stefan3DAI/posts/i-made-epic-with-176513744
[S9]: https://www.patreon.com/Stefan3DAI/posts/gemini-4-carbon-175016686
[S10]: https://zolotube.com/watch?v=_cyZyS1dOPU
[S11]: https://teapawt.net/_MaxBlade/status/2120109725740159390
[S12]: https://heat.pplx.app/
[S13]: https://www.nitter.cf/AravSrinivas?cursor=DAAHCgABHXiuo8h__-wLAAIAAAATMjEyMjc5ODQyNTg0MjUzNjc0MAgAAwAAAAIAAA
[S14]: https://dev.epicgames.com/documentation/unreal-engine/physically-based-materials-in-unreal-engine
[S15]: https://dev.epicgames.com/documentation/unreal-engine/material-inputs-in-unreal-engine
[S16]: https://dev.epicgames.com/documentation/unreal-engine/instanced-materials-in-unreal-engine
[S17]: https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties
[S18]: https://dev.epicgames.com/documentation/en-us/unreal-engine/ik-rig-in-unreal-engine
[S19]: https://docs.blender.org/manual/en/latest/render/cycles/baking.html
[S20]: https://docs.tripo3d.ai/animation/rig-v2-0-20250506.html
[S21]: https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-release-notes
