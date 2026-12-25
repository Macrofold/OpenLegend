# Playable procedural landscapes

| Status      | Current progress                                             | Last updated         |
| ----------- | ------------------------------------------------------------ | -------------------- |
| In progress | The next goal is a demo in Main’s existing playable opening. | 2026-12-22 10:10 UTC |

**Goal.** Give a traveler a reason to take a detour, a reason to settle and a reason to return. Let a creator revise one approach without rebuilding the valley. Aim to meet or exceed Crimson Desert’s landscape craft in normal play, with the human scale and working settlements of Pax Dei. Judge an original place by the [bundled world’s art direction](../../art-direction/decisions.md#current-visual-requirements) and [playable landscape requirements](../features/unreal-player/landscapes-and-building.md).

**Playable today.** Main has [footing and wading](../worlds/base/navigation.md), [finite fishing](../worlds/base/river-fishing.md), animal behavior and [rain exposure under shelter](../worlds/base/editable-shelters.md#ordinary-daily-rain-and-the-roofs-benefit). The daily 16:00–18:00 shower affects materials. Regional weather and visible precipitation are future experiments. Decorative trunks can shorten the camera or intercept clicks even where a body can pass. Test those separately from physical movement.

## Opening demo and expansion

**First, make the existing opening worth showing.** Let someone walk through a beautiful landscape, speak and interact with nearby characters driven by live AI, then try the initial combat system. Choose work by how much it improves those moments in actual play. [AD10](../maintainers/art-direction.md#ad10--environment-approval-samples) tracks the demo separately from the [complete first playable](../maintainers/first-playable-validation.md).

**Regional production comes later.** Construction, settlements, rewarding expeditions and a larger map can wait until there’s a game to play beyond the opening.

1. **Approval samples.** Reuse the opening work and test each discipline at its intended final quality on a small example. Before investing in a village, demonstrate a cottage the player can build, modify and destroy.
2. **Miniature world.** Connect the samples in one playable place. The cottage can anchor the hamlet beside a field. The woodland can hold wildlife and a contested ruin. Verify that play, procedural placement and saved changes work together. Keep this world as the quality reference for future generated regions.
3. **Regional expansion.** Apply the proven methods over more ground. Compare quality, variety, performance and production cost against the miniature world. Investigate specific scaling risks early where useful. The [10× area trial](procedural-landscapes-tech-design.md#qualification) measures feasibility without committing to mass production.

## A journey worth generating

_South Ridge sample updated 2026-12-22 17:07 UTC._

The optional [South Ridge sample](../worlds/base/landscape.md#regional-development-sample) triples Main’s area with a limestone pass, wooded lane and two more wading crossings. On the eastern climb the crest bends away from the trail, revealing a hollow and a second rise. The [surveyed slopes](../../art-direction/studies/2026-12-17-main-outdoors/south-ridge.md#survey-patch) affect footing and sight. Scanned rock faces follow the physical ledges. Hills beyond the map are scenery. [Packaged Mac walks](../../art-direction/studies/2026-12-17-main-outdoors/south-ridge.md#packaged-mac-evidence) include reopening the sample.

The journey below targets the planned 10× trial. Preserve the ordinary opening and its journeys. Use the same game, starting-world preparation and save path.

1. **Find a destination.** From the hearth, pick out a distant public landmark by its silhouette, such as a roof or ruin. Lose and regain the view through trees. Find a crossing by the break in the bank, gravel, slope and wear. Reach the landmark, look back and return by another route. Leave quiet stretches. A scenic backdrop can frame the view. Any landmark presented as a destination needs a real approach. Make the end of playable ground apparent before a long walk.
2. **Choose a route.** Compare a short wet ford with a longer dry crossing. Check footing, time, body wetness and what each traveler knows. Test steering, click travel and the approach to a usable object. Have an NPC who prefers to stay dry choose a route. A longer road may be quicker. Block one approach with a built barrier and try the detour. Preserve the distinction between a blocked route, an unknown alternative and a search still in progress. Follow [travel decisions](../features/navigation/travel.md).
3. **Use the land.** Walk through ground cover, around a substantial trunk and up to a real finite source. Show which actions are available and why a visible attempt fails. Check clearance for different bodies, work space, entrances, camera rotation and cursor selection. A painted track alone cannot speed travel. A decorative hedge cannot supply privacy.
4. **Change it and return.** Build on supported ground through ordinary construction, revisit from the far bank, change or remove the structure and reopen the save. Check access, remaining materials, shade, vegetation, reflections and the view through the doorway. Compare a witness with an absent observer. The witness can learn the change immediately. The absent traveler retains the old account until observation or a report updates it. Distinguish seeing a roof from identifying a place, visiting it or learning who built it.

## What scenery promises

For each family decide separately what it blocks, supports, conceals, supplies and allows someone to change. The [current outdoor layer](../worlds/base/landscape.md) already dresses Main. Promoting selected objects into gameplay is new work.

| Role                | Player expectation                                                                                                                                                                                                         |
| ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Decoration          | Grass, flowers, small stones and distant silhouettes can vary with graphics quality. They grant no footing, obstruction, cover, resources or knowledge. Keep them clear of interactions.                                   |
| Physical scenery    | Someone walking or aiming at a substantial tree, cliff or boulder encounters its authored shape. Represent passable gaps and supporting ledges accurately. Sight, sound and cover follow the actual material and geometry. |
| Interactive scenery | A plant, tree or log has an identity and supported actions. Show the real available state, including depletion or removal. A second visitor encounters the remaining supply.                                               |

Start with one physical trunk and a separate, existing gatherable source.

**Hunting and combat.** Compare [Main’s stag, stone screen and southern detour](../worlds/base/first-threat-encounter.md) with a hunting approach using existing animal behavior on the new ground. Keep a way around the encounter. Move into cover, step out and retreat. Check each participant’s sight and test [arrow interception](../features/physical-combat/attacks.md) from screened and open positions. A rock can intercept an arrow even when the archer sees the target. A clear shot can miss.

**Follow-on experiment.** Try felling a designated tree where the world supplies the action, tool, work and yield. This is outside the first regional trial. Qualify a safe work stance and landing space. Cancellation before the cut leaves the tree standing. A successful cut can open a gap or leave a blocking log. Revisit after another actor tries the same action. Gathering fallen branches today does not cut the parent tree. The [destructible environment specification](../features/destructible-environment/README.md) now defines the full behavior: every reachable tree, how it falls, what it leaves and how it grows back. Use it for the experiment's rules. This experiment remains a way to learn before that work is delivered.

## A creator’s revision

Draft the place outside the running game. Describe the intended experience, references, permitted changes and fixed places in ordinary language. Inspect a proposed plan, a ground profile, views along the walk and the consequences for actual trips and sites. Keep, adjust or reject the proposal. An unsupported operation, stale starting point or failed check leaves the accepted place intact. Identify what prevented it and what remains editable. A draft grants no right to alter a running world.

Compare a meeting place beside the supply road with a retreat behind a shoulder of ground. Reuse the same kit and destination. Move just the approach on a fresh draft, preserving doors, landing, usable site and explicit exceptions. Check who now passes the site, what they can see, how long the trip takes and whether anything unrelated moved. A second valley must offer a different choice even with the same buildings. See [study layouts](../research/procedural-generation/README.md) and the [crossing town and gorge](../../research/environment-production/continent.md#try-the-same-kit-in-a-second-valley).

## Longer-term experiments

Validate these separately. Gameplay effects require world rules. Visual cues alone cannot change what a traveler can do.

- **Weather and seasons.** Walk from rain into shelter and back. Check visible rainfall, wet surfaces, runoff and gradual drying across the roof edge. As a front passes, align sky, light and visibility. Test a shared wind across trees, grass, dust and mist. Revisit the same slope through leaf fall, snow accumulation, thaw and new growth where the regional climate supports them.
- **Shallow water.** Build on Main’s wading ripples and stone wakes. Place an obstacle in the flow. Check that water splits around it, rejoins downstream and recovers when the obstacle moves or disappears. Check a still pool for false drift. Changing levels, physical currents, flood risk and alternate crossings need separate trials.
- **Traversal.** Study cliffs, ropes, caves, overhangs, climbing, swimming, diving, boats, mounts and aerial routes where appropriate. Each needs its own clearance, cost, approach, safe exit, interruption and return behavior for eligible travelers.
- **Ecology and history.** Compare the same place months later. Hunting pressure might move deer, timber cutting could open a forest, and a bridge could divert traffic from a ford. Explore habitat, migration, regeneration, cultivation, fisheries, fire spread, damage, abandonment and growing settlements. Weathering, worn tracks and ruins must follow authored history or actual use. A plausible shortcut alone gives no evidence of traffic. Terrain deformation and destruction require separate mechanics.

## Acceptance

For regional acceptance, require the [implementation checks](procedural-landscapes-tech-design.md#qualification), [visual comparison](../production-workflows/unreal/landscapes.md#compare-the-walk) and [ordinary walk, two observers and human review](../features/unreal-player/landscapes-and-building.md#acceptance). A player without directions should be able to find and describe the destination, choose a site, and recognize what changed. Record the desire to explore or return separately from successful navigation. Mike judges fidelity and atmosphere in motion. Leave unavailable construction, participant, platform and performance evidence open.

## Maintained records

- [Implementation and dependencies](../maintainers/spatial-world.md#sw20--playable-procedural-landscapes) · [Art acceptance](../maintainers/art-direction.md#ad09--landscape-and-asset-comparisons)
- [Spatial limits](../limits/spatial.md#scaling-playable-landscapes) · [Opening scope](../limits/first-playable-world.md)
- [Technical design and resync](procedural-landscapes-tech-design.md) · [Production workflow](../production-workflows/unreal/landscapes.md)
