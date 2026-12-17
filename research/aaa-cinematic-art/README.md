# Open Legend: AAA cinematic art production

**Decision: December 16, 2026 (New York). Research snapshot: December 16–17, 2026.** This is a founder's production handbook and comparative art study for the bundled medieval world, not a claim that the game already looks like its references. [Current art direction](../../art-direction/decisions.md) owns the decision; [AD03/AD09](../../docs/maintainers/art-direction.md) own open art delivery. The Unreal 5.9.0 desktop development baseline stands. No change to release gates, game code, platform scope, engine settings or published assets follows from this research.

## What I would build first

1. **Use cinematic naturalism as the baseline and test romantic realism as the likely house look.** Build believable geometry, surfaces and motion; make it feel like a legend by controlling what the eye sees first, what the light reveals and what weather and people have done to the place. Don't require visible brushwork until it survives a camera move. Avoid the false choice between stock realism and painting everything.
2. **Build one short, playable walk before widening the map.** Reuse the Southern resting hearth comparison where practical. Begin with one camera-matched fork or ford, approach, threshold, hearth, worker and one meaningful world change. Player walks both directions, interacts, leaves and revisits. A ready-made kit and library materials should get this to first play faster than building a generator.
3. **Use marketplace/scan/procedural sources for breadth, make only the signature pieces.** First original prop should be visibly specific to this place (e.g. a carved river toll marker or a work-worn tool), not another barrel. Make one controlled prop generation trial. Own your material grammar and asset contracts regardless of supplier.
4. **Treat characters and motion as their own discipline.** Prototype with a proven rig, motion bank and ordinary clothed body. Finish one signature face, ordinary outfit, armor layer and interaction before promising configurable realism for dozens of characters. A high-fidelity standing character is easier than one that looks alive while talking, walking uphill and reaching for an object.
5. **Scale by measured cost per accepted in-game result.** Generation speed or a nice turnaround is not yield. Count failed generations, repairs, motion/collision and packaging work. A source that takes 30 seconds to generate and all afternoon to fix loses to a library asset you can integrate in an hour.

**AI vs. AAA:** Good generators make realistic _inputs_ easier to obtain than a unique, hand-authored surface style. Realism still exposes defects in anatomy, motion, material response and asset-to-asset consistency. Build a believable rendering/animation baseline with fast assets; spend the saved time on restraint, direction and the most memorable ten metres rather than on higher-resolution everything. AAA is a finish target on representative playable moments, not a promise of Rockstar's content density or production scale.

## Where to read

| Chapter                                                                      | What it answers                                                                                                            |
| ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| [01 · From zero to a finished playable slice](01-master-plan.md)             | Beginner skills, buying vs. making, source-to-package workflow, milestones, resourcing and acceptance                      |
| [02 · Studio and visual style study](02-style-study.md)                      | Pax Dei, Fable, Crimson Desert, GTA VI, Disco Elysium and other production examples; matched visual hypotheses and scoring |
| [03 · Materials, props and construction](03-materials-props-building.md)     | All surfaces, scans, props, kit design, construction state, collision, interior and wear                                   |
| [04 · Terrain, habitats, levels and water](04-world-environments.md)         | Geography, terrain elevation, settlements, caves, plants, rocks, rivers, streaming and procedurally placed worlds          |
| [05 · People, wardrobe, creatures and motion](05-characters-animation.md)    | Character production, modular armor, cloth, hair, creatures, rigging, animation, contact and crowd levels                  |
| [06 · Light, skies, weather, effects and rendering](06-rendering-effects.md) | Cinematic staging, visibility, wetness, weather, Niagara, restrained magic, audio and platform/performance gates           |
| [07 · Generative AI and scalable production](07-ai-production.md)            | Tool evidence, what AI helps by discipline, how to compare Meshy/Tripo and when to stop, repeatability and provenance      |
| [08 · Coverage ledger and release checks](08-coverage-and-qualification.md)  | Asset categories people forget; who owns each seam, recording template, performance/quality and production sign-off        |
| [09 · Premade-source shortlist](09-source-shortlist.md)                      | A concrete studio and marketplace starting basket, with inspection and replacement criteria                                |

Read in order if starting from scratch; use individual chapters at the point of need. Existing specialist guides remain owners: [asset intake and storage](../../docs/asset-workflow.md), [Unreal art handoff](../../docs/production-workflows/unreal/art.md), [people from parts](../../docs/production-workflows/art-flows/people.md), [animation](../../docs/production-workflows/art-flows/animation.md), [AI prompt research](../../art-direction/research/ai-asset-prompting/README.md), [procedural world research](../../docs/research/procedural-generation/README.md), [Unreal 5.9 trials](../unreal-engine-5-9-capabilities-and-workflows.md). Earlier pixel and stylized studies remain historical evidence; their lessons on stable images, motion and shape are still useful.

### Evidence rules

Studio presentation or shipped observation ≠ how an undisclosed asset was made. Vendor support ≠ output quality. Demo ≠ shipped gameplay. Study images ≠ identical 3D conditions. Recommendations are Open Legend hypotheses until measured. Tool/platform feature claims below cite primary references; verify exact versions before adoption. No tool purchases, source downloads, package tests or performance measurements were made for this handbook unless a study explicitly records them.
