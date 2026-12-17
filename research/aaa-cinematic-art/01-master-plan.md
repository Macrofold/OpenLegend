# 01 · From zero to a finished playable slice

[Research index](README.md)

## The first decision: play a small place, not a preview collection

Start from the existing Southern resting hearth approach. Prove the live look on familiar art before making or buying new assets. Then let one useful prop, surface or building piece pass through the actual package. The [first rehearsal](18-first-production-rehearsal.md) names the test order; [learning labs](19-learning-labs.md) give small exercises if a technique is unfamiliar.

| If this is missing | Learn or do this first                                                                                        | Move on when                                                                              |
| ------------------ | ------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| Reliable fit       | Units, axes, pivots and a blockout with the real player and camera.                                           | A door, path and interaction read at gameplay scale and still work after reimport.        |
| Cohesive mood      | A neutral material bench and the same scene in two lights.                                                    | Surfaces look like their material, not a baked photograph, in daylight and warmth.        |
| Reliable import    | One existing approved object through the [Unreal art handoff](../../docs/production-workflows/unreal/art.md). | The selected revision is visible and behaves as intended in the full-art package.         |
| Human presence     | One already accepted body and one short action.                                                               | Contact, motion and intent read at close and normal camera without a new rig.             |
| Enough variety     | Reuse the same palette in a practical, less composed second layout.                                           | It feels like a different place, not just a rearranged demo set; repair work is measured. |

Blender is the editing workbench and Unreal is where the result is assembled and judged. Use a blank sample project only to learn an isolated tool, not to replace the Open Legend import and asset path. [Epic Interchange](https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-assets-using-interchange-in-unreal-engine) and the [Game Animation Sample](https://dev.epicgames.com/documentation/unreal-engine/game-animation-sample-project-in-unreal-engine) are useful controls.

While the look comparison is open, agents can independently check a neutral material, the closed chest or a garment fit in separate workspaces. Do not have them all change the shared lighting, art index or body rig. One person or agent should keep the selected references and exact revisions in the existing [study record](../../docs/production-workflows/art-flows/study-record.md), with one reason for each choice. After the look comparison, review those accepted candidates together against the control before expanding a family.

## A small team's work split

- **Mike / art direction:** choose the interpretation, review one comparison at a time, decide silhouette/appeal and unacceptable compromises. Never review from a contact sheet alone.
- **Environment and technical art:** build a place from a few well-matched materials and parts. If this stalls more than once, a generalist who can diagnose both art and import may be the first useful specialist.
- **Character and motion:** target an actual bottleneck, such as garment fit or believable hand contact, before commissioning a catalogue.
- **Agent/automation:** enumerate sources, record evidence, export and validate repeats, generate candidates, assemble review, diff settings and detect obvious errors. Humans own shape, likeness, craft, meaningful action and final taste.
- **Gameplay/engine:** approves required body/environment state and platform contracts. Artists can suggest new cues or interactions without declaring them canonical from look alone.

## Lane selection and economics

**Where AI helps most:** a realistic starting point can be faster than a bespoke painted world because existing scans, hand-authored packs and conventional materials already get you close. A generator can quickly offer alternate shapes. At high fidelity, bad eyes, weightless feet and a gate that looks open but blocks movement stand out more, not less. Keep the source that gives the strongest result you can actually finish. Judging one in-game scene is a better test of the direction’s cost than comparing two prompts.

Use four asset classes: **background/decor**, **repeated usable**, **high-impact/close**, **system kit**. Library/scans tend to win decor; tune recurring assets once well; hand-finish high-impact faces and props; build kit semantics parametrically. For the first region, source most ordinary static art. Spend original authoring on the landmarks that guide travel, the people and actions visible at close range, and the parts players can meaningfully change. Ask what the player sees, touches or changes before specifying density. Record fees and active time across acquisition, rejects, cleanup and integration. Compare per accepted asset of the same job and note if one source is faster to replace. Do not project studio throughput from a single lucky generation.

**Small-team medieval precedent.** [Manor Lords’ Greg Styczeń](https://www.unrealengine.com/developer-interviews/solo-dev-makes-sophisticated-sim-manor-lords-using-unreal-engine) used Quixel scans and later hired specialists for bounded jobs such as mocap cleanup and event illustrations. His [developer write-up](https://store.steampowered.com/news/posts/?enddate=1657373740&feed=steam_community_announcements) describes costly rebuilding after early architecture mixed unrelated places and periods. The useful lesson is to choose a coherent construction practice per place before making many houses. Open Legend can still mingle cultures: make a borrowed form legible through its maker, use or trade, rather than making every neighborhood a catalogue of unrelated styles. Manor Lords started with a solo developer and then grew; it is not evidence that one person can deliver a persistent AAA RPG.

**Intake flow:** brief and source comparison → neutral turntable/reference → inspect geometry/rig/textures → normalize and fit → collisions/anchors/variants/LODs → register immutable revisions through existing workflow → full-art cook → in-play comparison and signoff. Use source naming that survives reimport; never rename authoritative world IDs to match a marketplace filename. Keep editable work and study media outside Git, source and metadata in existing owners. Have a replacement path for provisional assets, separately track permission before unbundled hosting, and keep temporary evaluation out of public asset locks.

See the [qualification ledger](08-coverage-and-qualification.md) for validation templates; [the AI chapter](07-ai-production.md) for candidate ordering and stop rules.

Use [starter assignments](20-starter-assignments.md) to hand one bounded piece of work to another artist or agent.
