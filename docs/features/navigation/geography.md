# Remembered geography

[Navigation](README.md) · [Travel](travel.md) · [Giving directions](directions.md) · [Size and alternatives](tradeoffs.md)

## What a traveler knows

A **map plot** is a fixed patch on one travel level, independent of land ownership. A **version** describes its layout at a particular change. Two people can share a version. One person can know yesterday's bridge, today's road and nothing about the yard beyond them.

| Information          | What it means                                                                                                                                                                                                                                                            |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Public geography     | The starting terrain and other features the world deliberately makes common knowledge. It can include established roads and settlements. A public starting layout remains usable where the traveler has no better information. Uncharted space outside it stays unknown. |
| Remembered geography | The freshest layout the traveler knows for a plot through observation, starting knowledge or [speech](directions.md). It replaces the entire older layout there, including cleared ground. Use the rest of the traveler's map as before.                                 |
| Present perception   | What this traveler can actually distinguish now. Current evidence can update a remembered plot immediately. Limited contact can constrain the next step without disclosing an unseen layout.                                                                             |
| Physical world       | What will actually carry, slow, wet or stop the traveler. This applies at every step regardless of belief. It includes unobserved changes and other bodies.                                                                                                              |

A layout records terrain and its condition, slopes, supports, connections, openings and the extent of fixed obstacles. Each traveler judges clearance and speed for themselves. A layout reveals no private names, ownership, keys, permission, occupants, stock, unperceived threats or live tracking.

**Knowing the way differs from witnessing an event.** Someone can describe the gap around a wall without having seen who made it. Recalling workers and suspecting the lord wanted to stop trade require their own evidence and interpretation. A map supplies neither a sighting nor a target to dismantle. Forgetting the workers need not erase the route. A belief alone cannot create a crossing.

On a personal map, distinguish live sight from remembered ground. For each remembered plot show whether the traveler started with it, saw it or heard about it, and how old or uncertain that knowledge is. Keep undiscovered details out of names, route previews, travel times and explanations. Inspecting a map never explores or starts travel.

## Where one plot ends

Use the [world's chosen size](../../worlds/base/navigation.md#ground-travel-and-map-sharing). Construction never moves the boundaries. On a dividing line, a point belongs to the side with higher coordinates along that axis. Apply both axes at a corner. Clip edge plots and include the world's outer boundary. A feature spanning plots contributes its part to each. A known barrier on a boundary blocks crossing from either direction, even at a diagonal corner.

Keep stacked roads, bridges and interiors separate. Preserve connections along slopes and steps. Seeing the start of a ramp need not reveal its far end. A wall can divide passage within a plot without splitting its memory. Include ordinary gaps around corners. An explicitly secret passage or protected interior remains a separate discovery for each person, even when the speaker knows it.

**One plot can contain several paths.** In this example the wall reaches both edges.

```text
┌─────────────────┐
│ A       █     C │
│         █       │
│ B       █     D │
└─────────────────┘
```

A traveler can go from A to B or C to D. To get from A to C they must find an opening or go around through other plots. Shorten the wall and a person may slip around its end inside this same plot. A wider traveler may still need the road. Blocking a crossing never means avoiding every point in a square.

## How a plot becomes known

1. **Observe.** Learn a plot when the traveler's senses distinguish ground they can travel on or a fixed feature affecting passage. A recognizable section of wall qualifies its plot. Smoke, an indistinct shape, a roof above an unseen floor or a collision felt in darkness cannot supply the missing layout. Contact can still halt a step. One view can qualify several plots. Camera angle and proximity alone grant none.
2. **Learn the whole applicable layout.** A glimpse of the near wall can teach the gap around its far end within the plot. It teaches nothing about the next plot or another level. This approximation applies to geography alone.
3. **Refresh on observation.** Regaining a qualifying view, distinguishing another part of the plot or perceiving a change there updates the whole plot. Seeing clear ground where the wall stood can restore a shortcut. Staring at an unchanged facade gives no live updates about construction behind it. Losing sight proves no removal. Observing unchanged ground again can confirm its age without creating another version.
4. **Hear a [description](directions.md).** Learn the speaker's layout as of the start of their utterance. Preserve its original observation time through every retelling. A report heard today can describe last winter.
5. **Resolve conflicts.** Reject a reported layout for travel if it contradicts what the traveler can see now. Otherwise use the freshest underlying observation, regardless of arrival order. For ties use known ordering within the moment, then prefer firsthand evidence, then keep the existing account. An undated report can fill a blank but cannot replace a dated account. Preserve meaningful disagreement in recollection. Never merge different versions of one plot or consult hidden truth to break a tie.

Starting knowledge can differ between a local and a visitor without inventing past visits. New construction never silently becomes public. Where a through route is unknown, a traveler can explore toward a visible edge. An old public road can still appear usable after a hidden rockfall.

## Changing the landscape

**Physical effects are immediate.** A navigation tile covers the ground whose paths are reconsidered together. Start with the same boundaries as map plots. When a lasting change alters travel, renew affected tiles without waiting for a trip request. Include the old and new footprints and any neighboring clearances or crossings affected. Leave unrelated districts alone. The result must match considering the full landscape known to the traveler.

- A wall, breach, new bridge, washout or deeper water can change clearance, time or exposure. Twelve scattered rocks can obstruct a road like one boulder. A hundred separate wall sections need no common name. Water need not be called a flood.
- Remember a doorway's last observed opening. Treat a swinging gate as uncertain until observed at rest. Save no intermediate swing as permanent geography. Actual clearance applies throughout the swing. A reported open gate can have closed. Walking never operates it.
- Under the planned [destructible environment](../destructible-environment/README.md), reachable trees are real. Felling one, dropping a trunk across a path, quarrying a pass or digging a ditch is a lasting change like any other here.
- People, animals, shadows, paint and purely decorative trees do not revise geography. Occupancy still matters, even when someone stands still.
- Group unwitnessed edits under the [world's timing rule](../../worlds/base/navigation.md#ground-travel-and-map-sharing). Preserve the half-built wall a passerby actually learned. Never wait for the interval to end to move, observe or share.

A hidden edit alone cannot change the traveler's plans, first turn, alternative, estimate or failure message. A known change can prompt [replanning](travel.md#changes-on-the-way). An unexpected obstacle can physically stop someone who never saw it.

### Joining memories of different ages

Use the traveler's version on each side. Cross only where the remembered approaches meet with compatible support, slope, height, opening and body clearance. A known barrier on either side blocks that crossing. A missing approach cannot be invented to join a bridge. Never consult a hidden newer version to make the join succeed or fail. Missing knowledge, a known physical gap and a temporarily unavailable calculation have different meanings.

For example, Alice remembers a bridge and both old approaches. She plans to cross. Bob has learned that the eastern approach washed away. He plans a detour even though he remembers the same bridge. Alice can discover the washout when it comes into view. If discovery comes too late, real support and contact rules decide what happens. Her earlier plan cannot hold her in the air. A new approach observed on the east leaves the west as she remembered it.

## Retention and return

Keep one active account per known plot and level with its source and age. Personal recollections can still describe earlier states. Forgetting or correction removes the affected basis. Use surviving independent knowledge, otherwise public geography or uncertainty. Never refresh from unseen ground or evict memories simply because a town grows.

Retire an obsolete layout when no one remembers it and no current world, public starting layout, unresolved speech or saved world still needs it. Count absent travelers. A historical sentence alone need not keep its full map. Restoring a save preserves its own geography, personal knowledge and pending choices. Nothing learned later, elsewhere or by another character carries back.

## Maintained records

[SW05 and SW07](../../maintainers/spatial-world.md#sw05--ground-navigation-and-scoped-route-discovery) · [SP10](../../limits/spatial.md#sp10) · [Ground and levels](../../spatial-world.md#ground-structures-and-levels) · [Knowledge](../../knowledge.md) · [Personal recollection](../noticing-and-remembering/what-a-witness-can-remember.md) · [Save and return](../../save-and-load.md)
