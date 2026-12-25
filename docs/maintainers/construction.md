# Construction delivery breakdown

**Status: designed December 25, 2026; nothing started and nothing authorized to build.** The [construction specification](../features/construction/README.md) owns the behavior. This page tracks what remains to deliver it. A checkbox here grants no permission: the project owner's go-ahead on a plan does.

**Parent:** [ND07](needs-design.md#nd07--editable-buildings-that-become-usable-homes). **Order:** after the opening demo, starting with the [AD10](art-direction.md#ad10--environment-approval-samples) cottage sample, unless [CON-Q06](../features/construction/README.md#open-questions) is answered differently. The [light camp](editable-shelters.md) keeps its own tracker and its remaining qualification.

## CON01 — Answers and technical design

**Dependencies:** none. **Owners:** project owner for the questions; construction for the design.

- [ ] Record the project owner's answers to [CON-Q01–CON-Q06](../features/construction/README.md#open-questions) and update the affected chapters and [values](../worlds/base/construction.md).
- [ ] Write the technical design. It covers how parts, plans, support and changed ground are represented and saved; how the light camp is replaced and not run alongside; and how materials, sizes and strengths stay in the bundled world's own content.
- [ ] Choose the [bounds that have no number yet](../limits/construction.md#bounds-not-chosen-yet) for stage 1 from measurements.
- [ ] Settle material amounts for stage 1 parts ([CON-N03](../features/construction/README.md#needs-design)), the planning view ([CON-N17](../features/construction/README.md#needs-design)) and controller drawing ([CON-N07](../features/construction/README.md#needs-design)).

**Exit:** stage 1 can be built without guessing at a rule, a limit or who owns it.

## CON02 — Parts that look right at every size

**Dependencies:** CON01's part list. **Owners:** [art direction](art-direction.md), AD10, [CON-N13](../features/construction/README.md#needs-design).

- [ ] Build the [example cottage](../features/construction/parts-and-materials.md#the-example-cottage) from the stage 1 kinds of part, at bays of 0.6, 1.1, 1.5 and 2.0 m, in Intact, Damaged and Nearly broken condition.
- [ ] Judge it in the game's own view beside a person, inside and out. Narrow a part's range if it looks wrong. Don't hide the problem.

**Exit:** the project owner accepts the cottage as the look of buildings, at every width it allows.

## CON03 — Stage 1: draw it and build it

**Dependencies:** CON01, CON02. **Chapters:** [planning](../features/construction/planning.md), [parts](../features/construction/parts-and-materials.md), [building work](../features/construction/building-work.md), [holding up](../features/construction/support-and-collapse.md).

- [ ] Draw, check, change and undo a one-story plan with rooms, walls, fences, openings and lean-to and gable roofs, using pointer, keyboard or controller.
- [ ] Build it in steps from materials nearby, stop and resume, and survive interruption, reconnection and restart without losing or duplicating anything.
- [ ] Apply the three support questions while drawing, building and removing. Apply the way-out check to every closing part.

**Exit:** the [stage 1 checks](../features/construction/scenarios.md#acceptance-by-stage) for planning and building pass in ordinary play.

## CON04 — Stage 1: live in it and change it

**Dependencies:** CON03. **Chapters:** [rooms](../features/construction/rooms-and-living.md), [changing](../features/construction/changing-and-repairing.md), [damage](../features/construction/damage-and-protection.md).

- [ ] Answer "What's this place like?" for rain, light and sound. Bar, open and close doors. Place simple furniture.
- [ ] Swap, repair, take down and force parts. Drop unsupported parts with a warning. Leave the right materials behind.
- [ ] Replace the light camp's building path, its values and its single-builder rule. Rebuild the starting world's camp, and one ready-made cottage, from the same parts.

**Exit:** the remaining stage 1 checks pass, and only one way of building exists.

## CON05 — Stage 2: any ground, and a warm home

**Dependencies:** CON04; [heat and materials](heat-and-materials.md) for [CON-N01](../features/construction/README.md#needs-design); [SW17](spatial-world.md) for changed ground. **Chapter:** [site work](../features/construction/site-work.md).

- [ ] Level, cut, raise, slope, ditch and lay paths with real soil. Offer the three ways to build on a slope. Travelers use the changed ground at once.
- [ ] Add footings, raised floors up to 1.5 m with ladders and railings, turf, cob, log and rough stone walls, wood shingles, hearths, chimneys, smoke holes, smoke, locks, keys and the sled. Settle loads and methods to learn ([CON-N02 and CON-N03](../features/construction/README.md#needs-design)).

**Exit:** the stage 2 checks pass.

## CON06 — Stage 3: together

**Dependencies:** CON04; the shared-work design in [cooperation](../features/goals-and-intentions/cooperation.md); [CON-N08, CON-N12 and CON-N18](../features/construction/README.md#needs-design). **Chapters:** [homes and settlements](../features/construction/homes-and-settlements.md), [NPC builders](../features/construction/npc-builders.md), [world choices](../features/construction/world-settings.md).

- [ ] Share plans, give and withdraw rights, build together, hand buildings over.
- [ ] NPCs plan, build, help, refuse, live in homes and react to a break-in, with or without a player nearby.
- [ ] Apply the world's protection setting, kept-clear places and the rule about other people's buildings. Provide "What changed here?" and "Rebuild as it was".

**Exit:** the stage 3 checks pass, including the break-in with an absent owner in a village and at a lone house.

## CON07 — Stage 4: bigger houses

**Dependencies:** CON05, CON06; [CON-Q03, CON-N05 and CON-N19](../features/construction/README.md#open-questions) settled first.

- [ ] Add the chosen rule for people on or under falling parts before any upper floor can be walked on.
- [ ] Add upper floors, stairs, cellars, hatches, cut stone, brick, tile, slate, hipped, flat and joined roofs, balconies, scaffolding and saved designs.

**Exit:** the stage 4 checks pass.

## CON08 — Stage 5: great works

**Dependencies:** CON07; [CON-N01 for fire, CON-N08, CON-N11 and CON-N15](../features/construction/README.md#needs-design).

- [ ] Add bridges, towers, walkable walls, gatehouses, castles, town projects, fire, asking in words and sharing designs between worlds.

**Exit:** the stage 5 checks pass.

## CON09 — Safety wherever strangers can meet

**Dependencies:** whichever stage first lets strangers reach someone's building.

- [ ] Before that stage opens to strangers, deliver the way-out check, no building onto other people's buildings, careful taking down only for caretakers and people they allow, kept-clear places, no digging under buildings, evidence, "Rebuild as it was", and the notice that buildings can be damaged while people are away.
- [ ] Work through every row of [building used to harm others](../features/construction/damage-and-protection.md#building-used-to-harm-others) with two people who are trying.

**Exit:** no known way to trap, seal out or undermine someone remains.

## Not scheduled

[CON-N04, CON-N06, CON-N09, CON-N10, CON-N14 and CON-N16](../features/construction/README.md#needs-design) need a separate decision to design them.

## Maintained records

- [Specification](../features/construction/README.md) · [Values](../worlds/base/construction.md) · [Limits](../limits/construction.md) · [Maintainer index](README.md)
