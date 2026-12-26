# Sharing ground paths and doorways

| Status      | Current progress                                                                                                                 | Last updated |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Ground walking, doorway courtesy and open-ground stationary-blocker bypass are implemented, with packaged play still to qualify. | 2026-12-26   |

A player can click through a busy camp, stop for someone walking across the path, and carry on toward the same destination when there is room. A companion can follow through a gate without merging into the player or repeatedly starting and abandoning its approach. Ordinary walking should accomplish this with the existing ground click, WASD, Follow and Stop controls.

Rust resolves the ground occupied by each moving or stationary body. Unreal previews the controlled character on the granted part of its route. The [technical design](ground-movement-conflicts-tech-design.md) covers the movement, save and presentation contracts.

## Behavior in play

- **Someone crosses your route.** Walk as far as the body can safely travel. If a person or animal temporarily blocks the route, keep the destination and wait. Resume at the ordinary walking speed when the next step is clear. Time spent waiting earns no extra distance. The player's gait and following camera use the displayed movement, including the stop.
- **You change your mind.** Pressing WASD while the click-walk is waiting takes over at the position shown on screen, even if a reply arrives late. Releasing the keys stops manual movement. An accepted replacement click starts its own walk. Stop ends the current walk. The old route cannot resume after cancellation. A player holding a direction retains control of that direction and can turn or retreat immediately.
- **Two walkers meet at a single-file entrance.** At a built gate or a narrow opening identified by the map, a body already crossing has priority to leave when there is room. Of the walkers who can enter safely, the one waiting longest goes first. A simultaneous arrival has a stable order. Two walkers following routes can see each other approach. One can step aside, then rejoin its route once the exit clears. Holding a movement key never volunteers a sideways step. Side-by-side walkers can move independently wherever their actual bodies and routes fit. A walker on a deck and another passing beneath it can share the same horizontal coordinates.
- **The way really is blocked.** Someone standing in the only exit keeps their footing. A queue gives nobody permission to push them or open a closed gate. Ordinary gaps between walls also stop overlapping bodies. A routed walker may make a short, checked yielding step where there is room. Two bodies wedged in an unmarked gap can remain blocked. On open ground, if a person you can see is standing still in your path and there is clear, supported room to step around them toward your destination, a routed walk takes a short checked detour around them and carries on. If walls, other people, water you are avoiding, an unseen body or the destination itself leave no safe way past, the walk waits in place, and you can still steer around or click elsewhere. Existing interruption, cancellation and action deadlines still apply.
- **You act while someone is in the way.** Melee reach, projectile contact, and the start of work use the movement that actually occurred, including the stationary part of a wait. Waiting alone keeps an ordinary NPC’s plan alive. A fleeing animal can choose a different escape route, and a companion still follows only on evidence available to it. A player can see their own progress stop for an unseen obstruction. The movement update reveals no hidden person, plan, queue or position.
- **You save with two people waiting.** Continuing the same eligible routed actions preserves their order and their actual positions. Someone standing in the entrance still occupies that space. Fresh input is required to resume manual steering after a restart.

## Acceptance

First establish that an ordinary click, a routed approach and WASD respect the same occupied space. Then qualify two approaching walkers at a one-person entrance with room to yield, a stationary blocker and a closing gate. Repeat with a WASD takeover during the wait and with a save taken between arrivals. The second walker must get through once the first leaves and the route is free. Movement, arrival, combat and observer checks must agree on where each body actually went.

Compare the cost on clear ground, at a contested passage, and at the same passage with extra distant actors. Qualification of the native rules can proceed without opening the game. A packaged playthrough separately establishes how contact, waiting and resuming look under delayed updates. The [technical design](ground-movement-conflicts-tech-design.md) owns the isolated comparisons and implementation sequence.

## Maintained records

- [SW07.2 implementation and qualification](../maintainers/spatial-world.md#sw07--dynamic-obstacles-conflicts-and-support-loss)
- [SP09 limits and constraints](../limits/spatial.md#sp09)
- [Ground clicks and keyboard takeover](unreal-engine-5-migration-movement.md#ground-click-movement)
