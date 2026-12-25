# Construction — proof of concept played, December 25, 2026

A player can draw a one-room timber house on the ground, build it part by part with materials they carry, walk in, and find it again after a server restart. This page records what was played and what was not. It is not evidence of enjoyment, of a crowded world's cost, or of the rest of [stage 1](../projects/construction-tech-design.md#rest-of-stage-1).

## Revision and environment

Branch `claude/modest-raman-3e3135`, final changes on top of `b4901fb03`. Five disposable worlds made from the current starting definitions, PostgreSQL on loopback, `AI_BUDGET_USD=0`, no provider calls, **$0 spent**. The packaged Mac client ran in the background at 1920 × 1080 with its built-in input driver. Checks marked HTTP sent the same signed commands the client sends. Most play used an unoptimized server on a heavily shared Mac. Timings below are from an optimized server.

## What was played

The numbered rows are the [design's checks](../projects/construction-tech-design.md#checking-it).

| Check                      | Result                                                                                                                                                                                                                                         | Through |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| 1. Bays                    | Walls of 1.2, 2.2, 4, 5 and 5.5 m give 1, 2, 3, 3 and 4 bays, as in the [worked examples](../features/construction/parts-and-materials.md#sizes-and-bays).                                                                                     | HTTP    |
| 2. The 5 × 4 m cottage     | 22 steps, 52 parts, 122 seconds. It used 24 timber, 18 panels, 4 roof frames and 6 thatch.                                                                                                                                                     | HTTP    |
| 3. Stopping                | Stop in the middle of a part, then **Keep building**, finishes the house. No material was lost.                                                                                                                                                | Client  |
| 4. Running out             | "You need more framing timber." at zero carried, with 0 of 5 shown. Fetching more and carrying on works.                                                                                                                                       | Both    |
| 5. Standing on a wall line | The builder steps off and the wall goes up.                                                                                                                                                                                                    | HTTP    |
| 6. Save and restart        | Both houses returned with every part, and the same materials in hand.                                                                                                                                                                          | Both    |
| 7. Doorways and walls      | Walking in and out through a doorway works. Walls block.                                                                                                                                                                                       | Client  |
| Drawing                    | Two clicks or one drag. Wall, door and window by clicking a section. A door is added by itself when none is chosen.                                                                                                                            | Client  |
| Whole houses in the client | Several, including a 3.75 × 2 m house and a 2 × 2 m shed from first corner to "This building is finished."                                                                                                                                     | Client  |
| Supplies                   | A click anywhere on a stack opens it. Picking up the whole stack works for timber, panels and roof frames.                                                                                                                                     | Client  |
| Full darkness              | A 15-step house without the builder walking into the walls just built.                                                                                                                                                                         | HTTP    |
| Places that don't work     | Boulders: "Something is in the way here." River and the clearing's edge: "The ground isn't level here. Try a flatter spot." 9 × 7 m: "Timber can cross up to 5 meters. Make one side shorter." No door: "This would leave no way out of here." | HTTP    |

A part takes 4 to 7 seconds including the short walk to it. The first route after new walls takes under 0.3 seconds, against 6 seconds and more on the unoptimized server. A finished part shows within 0.7 seconds, and took nearly 3 on an overloaded one.

## Known gaps

- **Someone standing in the way holds up the builder.** A deer standing in the clearing stopped one walk for 33 seconds and another for over 70. This is the general [waiting rule](../projects/ground-movement-conflicts-feature-spec.md#behavior-in-play), tracked in [SW07.2](../maintainers/spatial-world.md#sw07--dynamic-obstacles-conflicts-and-support-loss). The building panel only says "Working".
- **Wild animals have not yet been seen running from people.** Two hares close to the starting residents were alarmed, as [the rule](../worlds/base/animal-responses.md#people-coming-near) says, and each chose a place to run to. Neither got a route. Both stood still for more than three minutes, one of them with the player half a meter away. The player's own click-walk was accepted and never started either. This was an unoptimized server on a heavily loaded Mac, played over HTTP, and the test was stopped there. The cause is not proven. The likely one: routes are worked out one at a time with a 20-second limit each, and an animal's escape route is taken up only after every waiting walk, so slow searches can keep it waiting without end. Repeat it on an optimized server first. If the hares still stand still, the fault is in the code.
- **People making room for a builder has not been played.** The [rule](../projects/construction-tech-design.md#making-room) compiles. No idle, busy, sleeping or steered person has been tried.
- **An overloaded database pauses the world.** One save passed its 5-second limit, and the world stopped as designed until a restart.
- **An empty "Actions" box stays open** after picking up a whole stack, until it is closed. Every item pile does this.
- **Not measured or judged:** [EX1–EX4](../projects/construction-tech-design.md#changes-to-test-alone-before-and-after), frame rate with many houses, a second player watching, and the look of parts at every size ([CON02](../maintainers/construction.md#con02--parts-that-look-right-at-every-size)). Nobody but the author has reviewed the code.
