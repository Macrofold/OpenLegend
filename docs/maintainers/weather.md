# Weather work

| Status      | Current progress                                       | Last updated |
| ----------- | ------------------------------------------------------ | ------------ |
| In progress | Server climate written. Consumers and client underway. | 2026-12-25   |

[Weather](../features/weather/README.md) owns behavior and the [technical design](../projects/weather-tech-design.md) owns contracts, steps and [experiments](../projects/weather-tech-design.md#experiments). This page owns what is done, what is left and what each piece must show.

## Delivery

| Task | Delivers                                                                                 | Shows it works                                                                                               | Status        |
| ---- | ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ------------- |
| WX01 | Authored climate, its days, ground memory, lightning schedule. Daily rain window removed | A world prints the same weather for the same seed and hour, before and after a restart                       | In progress   |
| WX02 | Exact 120-second and strike deadlines in the time driver                                 | One game day advanced in small and large steps gives the same wetness, warmth and strikes                    | In progress   |
| WX03 | `clock.weather` for players                                                              | The view changes only at a new stretch or label                                                              | In progress   |
| WX04 | Wetness and warmth, Wet, Cold and Freezing, one shared wetness for wading                | A person left out in the storm grows cold and never dies of it. A fire or roof ends it                       | Not started   |
| WX05 | Rain and snow eat uncovered fires                                                        | The same fire lasts its usual time under a roof and a quarter of it in a downpour. Forecast and result agree | Not started   |
| WX06 | Rain and wind hide quiet sound                                                           | Ordinary speech is clear at 2 m and lost at 6 m in a downpour, and unchanged on a calm day                   | Not started   |
| WX07 | Fog, snow and rain shorten sight                                                         | A guard loses sight of someone in fog and remembers where they were                                          | Not started   |
| WX08 | Strikes: warning, harm, one witnessed event, scorch                                      | Two clients agree on place and moment. Nobody dies. A roofed person is unhurt                                | Not started   |
| WX09 | NPCs know the weather they stand in, and can choose shelter or a fire                    | A cold NPC's choices include real nearby cover. Rain starting causes no model call                           | Not started   |
| WX10 | Client weather state, sky, cloud, light, fog and shared shader values                    | [Six conditions at noon](../features/weather/seeing-and-hearing.md#what-demonstrates-it) are unmistakable    | Not started   |
| WX11 | Rain, sleet, snow, splashes and the shelter picture                                      | Dry inside, raining outside, in both directions through a doorway                                            | Not started   |
| WX12 | Wet, puddled and snowy surfaces, plants moved by one wind                                | Soil, bark, stone, leaf and cloth respond differently, and dry again                                         | Not started   |
| WX13 | Bolts, flashes, warning glow, scorch, flash limit                                        | WE5                                                                                                          | Not started   |
| WX14 | Rain, wind and thunder sound                                                             | WE6                                                                                                          | Not started   |
| WX15 | Weather in the time display, two settings, development preview                           | Soft flashes and reduce motion keep the weather readable                                                     | Not started   |
| WX16 | Snow trails                                                                              | Tracks follow real movement and fill in                                                                      | Not started   |
| WX17 | Experiments WE1–WE6 with **Before \| After** results here                                | Results in [Measurements](#measurements)                                                                     | Not started   |
| WX18 | Reconciled guides, limits, help text and history                                         | No page still says rain is harmless to bodies and fires                                                      | Not started   |
| WX19 | Balance after a full cycle of play                                                       | [Open questions](../features/weather/README.md#questions-that-stay-open) answered                            | Awaiting play |

## Measurements

None yet.

## Later work

### WX20 — Tracks as evidence

**Needs design.** Tracks in snow are drawn for each player from movement they were shown. Making them evidence needs a shared record of who walked where, what a track reveals, how it fades, and how NPCs perceive and remember it without learning hidden identities. It belongs with [attention and investigation](attention-and-investigation.md).

### WX21 — Clothing that keeps you warm and dry

**Needs design.** Worn clothing gets wet but adds no warmth. A design needs warmth and rain resistance per garment, layering, what wet clothing loses, and whether undressing by a fire dries faster. It belongs with [clothing](../projects/people-from-parts-feature-spec.md) and must keep the [fire and roof answers](../features/weather/living-with-weather.md#staying-warm) sufficient for someone with nothing.

### WX22 — Thunder that NPCs can hear

**Blocked by [acoustic work](acoustic-stealth.md).** The server models hearing for speech only. Players hear thunder because the client plays it. An NPC learns of a strike by seeing it. Once sounds other than speech reach characters, a strike emits one with its place, and NPCs may react to it or mistake where it was.

### WX23 — Real thunder recordings

**Recommended.** [Listening research](../research/weather/unreal-rendering.md#sound) found that people rate even the best synthetic thunder well below recordings. Start with close cracks. Needs a licensed source.
