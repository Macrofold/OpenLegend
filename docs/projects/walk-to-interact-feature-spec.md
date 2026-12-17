# Walking into reach

| Status      | Current progress                                                        | Last updated |
| ----------- | ----------------------------------------------------------------------- | ------------ |
| In progress | Opening uses the actual Move at arrival with AC04.6 qualification open. | 2026-12-14   |

Choose Gather on a berry bush beside a wall. The nearest patch of ground is inside a sealed yard, but the bush is within reach from the path around the corner. The character should take that path, stop where they can actually gather and spend the usual time picking berries. The player should never have to click around the bush to discover which side works. An NPC choosing the same work with the same body, information and permissions gets the same opportunity.

Rust keeps the choices through a detour and plans with the character’s knowledge. Other walkers can make the character wait. A legal approach still requires a physical reach check before work begins.

## What the character meant

- **Go there.** A ground click, coordinate, offset or chosen remembered place keeps its exact supported destination. A point on a bridge cannot turn into the ground below it. Clicking past a gate never operates it.
- **Go near what I see.** A fresh request uses what the character sees now. An NPC choosing an offered approach uses the place shown in that choice. If the original sighting is no longer valid when selected, decline that choice. Once accepted, walk near the original position even if the person moves away. Report only the movement that happened. Skip travel when already near. Two people beside the same spot remain distinct choices.
- **Follow.** Only a continuing request updates its destination as the subject moves. Keep the selected observation, separation and stopping rules, including explicit last-seen pursuit. After losing sight, the walker cannot know where the subject moved behind a wall. [Follow and finite proximity](../worlds/base/navigation.md)
- **Do this work.** Where an action already includes travel, choose the standing place for the exact object, operation, tool and amount. Respect an explicit side or working position. A reachable alternative can rescue the same job. Under the [navigation target](../features/navigation/travel.md#changes-on-the-way), compare time across interchangeable approaches, preserving the chosen terrain constraints. It cannot substitute another person's supplies, switch tasks, or change a selected target. If someone picked the berries first, end honestly without an extra yield. An invitation, handover or other local-only interaction still requires its own prerequisites.
- **Open a container.** Selecting a bag shows only its permitted exterior. **Open** checks access and inspects it if allowed. When a visible ground container is out of reach, offer **Walk to and open**. Only that deliberate choice moves the character. Arrive, recheck the same bag and perform the normal inspection before showing its contents beside belongings. A changed or inaccessible bag stays closed. If the character loses sight of the bag on a detour, the walk can continue but opening requires a fresh choice. A missed screen update alone changes nothing. [Inventory](../ui-ux/inventory.md#open-the-object-and-keep-both-inventories-visible) · [J02](game-interaction-redesign-feature-spec.md#end-to-end-acceptance-journeys)

## What the player should see

Show the selected action through preparation, travel, waiting, work and the actual outcome. Keep live target details only while still permitted. Use existing action feedback, walking animation and inventory controls. Show elapsed work only when earned. A temporary obstruction can stop a walker and let them resume. The body and camera should settle during the wait. No sliding in place, walking through another character or jumping ahead when the route clears.

A blocked path, a lost target and a service that cannot finish a search have different remedies. Explain what the character can know and let the player choose again. Only real experiences can inform an NPC's next decision. A failed computation tells nobody about a hidden wall.

**Stop walking**, a newer destination or keyboard takeover immediately suppresses the pending automatic opening, even with a delayed reply. Keyboard control takes over at the character’s displayed position. Other work keeps its own interruption rules. Pausing, disconnecting, restoring or changing control ends automatic opening. A still-authorized page can be read while paused.

## Acceptance and scope

First carry the berry example from a real player action and an NPC choice to one visible yield or an honest interruption. Then qualify one-time movement, other existing travel-to-work actions, Follow and deliberate opening through the [implementation sequence and comparisons](walk-to-interact-tech-design.md#acceptance-and-experiments). Delayed preparation and current-format restoration preserve native work. Restoring never revives a client instruction to open a bag. Verify immediate feedback and controllable movement separately in the packaged client.

This is finite ground navigation. It promises neither the shortest route nor discovery of every possible place to stand. Automatic door use, thermal safety, searching for someone who vanished, new traversal types, crowd pathfinding and changes to targeting or world rules remain separate. Technical success alone cannot establish that players find the controls natural.

## Maintained records

- [AC04.6 delivery and acceptance](../maintainers/action-capabilities.md#ac046--walking-into-reach) · [IO08 walk identity](player-movement-input-tech-design.md#what-to-combine)
- [Search bounds](../limits/spatial.md#sp01), [sampling](../limits/spatial.md#la143), [traffic](../limits/spatial.md#sp09) and [opening limits](../limits/ui-ux.md#uxl06)
- [Technical design](walk-to-interact-tech-design.md) · [Movement intent](../action-capabilities.md#10-navigation-as-the-first-complete-vertical-slice) · [Ground movement](ground-movement-conflicts-feature-spec.md)
