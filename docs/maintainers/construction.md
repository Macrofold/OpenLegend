# Construction delivery breakdown

**Status: designed December 25, 2026. A [proof of concept](#con03--stage-1-draw-it-and-build-it) works; the rest isn't started or authorized.** The [construction specification](../features/construction/README.md) owns the behavior. This page tracks what remains to deliver it. A checkbox here grants no permission: the project owner's go-ahead on a plan does.

**Parent:** [ND07](needs-design.md#nd07--editable-buildings-that-become-usable-homes). **Order:** after the opening demo, starting with the [AD10](art-direction.md#ad10--environment-approval-samples) cottage sample. The project owner confirmed this order on December 25, 2026. The [light camp](editable-shelters.md) keeps its own tracker and its remaining qualification.

## CON01 — Answers and technical design

**Dependencies:** none. **Owners:** project owner for the questions; construction for the design.

- [x] Record the project owner's answers to [CON-Q01–CON-Q06](../features/construction/README.md#answered-questions) and update the affected chapters and [values](../worlds/base/construction.md). Done December 25, 2026.
- [x] Record the answer to [CON-Q07](../features/construction/README.md#answered-questions): an absent player's character can be hurt while defending, never killed or robbed. Done December 25, 2026.
- [ ] Bring this design and the destructible-environment design into line, as [listed below](#overlaps-with-the-destructible-environment-design), when both are on one branch.
- [x] Write the [technical design](../projects/construction-tech-design.md). It covers how parts, plans and support are represented and saved, how the light camp is replaced, and how materials and sizes stay in the bundled world's own content. Changed ground is designed with CON05. Done December 25, 2026.
- [x] Choose starting values for the stage 1 [bounds that had no number](../limits/construction.md#bounds-not-chosen-yet).
- [ ] Confirm those values with the four [measured experiments](../projects/construction-tech-design.md#changes-to-test-alone-before-and-after) (EX1–EX4).
- [x] Settle material amounts for stage 1 parts ([CON-N03](../features/construction/README.md#needs-design)): one part takes one unit of its material.
- [ ] Settle the planning view ([CON-N17](../features/construction/README.md#needs-design)) and controller drawing ([CON-N07](../features/construction/README.md#needs-design)).

**Exit:** stage 1 can be built without guessing at a rule, a limit or who owns it.

### Overlaps with the destructible-environment design

A second design was written at the same time, on the branch `claude/sleepy-haslett-e4988e`. It covers breakable trees, rocks, ground and buildings, in `docs/features/destructible-environment/` and `docs/worlds/base/natural-resources.md`. Neither branch contains the other. Read at commit `fdde1a4e0`, the two agree on real parts, slow and noisy breaking, warnings before a fall, and falling things that hurt but never kill. They differ here:

| Subject                                                          | This design                                                                       | The other design                                            | Suggested answer                                                            |
| ---------------------------------------------------------------- | --------------------------------------------------------------------------------- | ----------------------------------------------------------- | --------------------------------------------------------------------------- |
| How deep ground can be dug or raised                             | 3 m, and a cellar 2.4 m deep                                                      | 1.5 m                                                       | One number for open ground, and the cellar as an exception under a building |
| Digging near a building                                          | Refused within 1 m of a standing part, except in an order that keeps it supported | Refused within 1 m of any part, for everyone                | Keep the exception, or cellars and retaining walls can't be built           |
| Bare hands against walls                                         | Slow, on cloth, thatch and wattle                                                 | No effect                                                   | Choose one. Hands on thatch let someone with no tools get out or in.        |
| What a broken part leaves                                        | Loose goods, three quarters of its materials                                      | A low heap to clear with work, slow to cross and some cover | The heap can hold the three quarters                                        |
| Taking a part down carefully                                     | It comes back whole                                                               | It comes back in its present condition                      | These agree once worded alike: whole, and as harmed as it was               |
| Protection settings                                              | Three                                                                             | Open and Protected                                          | Use the three. Protected matches Safe while away.                           |
| Carrying soil, breaking times and noise, names for sagging parts | [Bundled values](../worlds/base/construction.md)                                  | Its own values                                              | One table, one set of names                                                 |
| Stages                                                           | Five                                                                              | Its own numbering                                           | Line them up in one plan                                                    |

Suggested owners: construction owns buildings, what holds them up, protection and ground work around buildings. The other design owns trees, rocks, open ground and the general rule for injuries from falling things.

## CON02 — Parts that look right at every size

**Dependencies:** CON01's part list. **Owners:** [art direction](art-direction.md), AD10, [CON-N13](../features/construction/README.md#needs-design).

- [ ] Ask the project owner about the [proposed way to make the final look](../projects/construction-tech-design.md#final-look), starting with concept pictures.
- [ ] Build the [example cottage](../features/construction/parts-and-materials.md#the-example-cottage) from the stage 1 kinds of part, at bays of 0.6, 1.1, 1.5 and 2.0 m, in Intact, Damaged and Nearly broken condition.
- [ ] Judge it in the game's own view beside a person, inside and out. Narrow a part's range if it looks wrong. Don't hide the problem.

**Exit:** the project owner accepts the cottage as the look of buildings, at every width it allows.

## CON03 — Stage 1: draw it and build it

**Dependencies:** CON01, CON02. **Build order:** [steps 8–10 and 16–17](../projects/construction-tech-design.md#rest-of-stage-1), after the proof of concept. **Chapters:** [planning](../features/construction/planning.md), [parts](../features/construction/parts-and-materials.md), [building work](../features/construction/building-work.md), [holding up](../features/construction/support-and-collapse.md).

- [x] Proof of concept, authorized by the project owner on December 25, 2026 ahead of the opening demo: draw one room, build it part by part in the real game, walk in, save and reload. [What it covers](../projects/construction-tech-design.md#proof-of-concept) · [What was played](../verification/construction.md)
- [ ] Play [people making room](../projects/construction-tech-design.md#making-room) for a builder in the real client: idle, busy, asleep and steered. The rule is implemented and [not yet played](../verification/construction.md#known-gaps).
- [ ] Draw, check, change and undo a one-story plan with rooms, walls, fences, openings and lean-to and gable roofs, using pointer, keyboard or controller.
- [ ] Build it in steps from materials nearby, stop and resume, and survive interruption, reconnection and restart without losing or duplicating anything.
- [ ] Apply the three support questions while drawing, building and removing. Apply the way-out check to every closing part.

**Exit:** the [stage 1 checks](../features/construction/scenarios.md#acceptance-by-stage) for planning and building pass in ordinary play.

## CON04 — Stage 1: live in it and change it

**Dependencies:** CON03. **Build order:** [steps 11–15 and 18](../projects/construction-tech-design.md#rest-of-stage-1). **Chapters:** [rooms](../features/construction/rooms-and-living.md), [changing](../features/construction/changing-and-repairing.md), [damage](../features/construction/damage-and-protection.md).

- [ ] Answer "What's this place like?" for rain, light and sound. Bar, open and close doors. Place simple furniture.
- [ ] Swap, repair, take down and force parts. Drop unsupported parts with a warning. Leave the right materials behind.
- [ ] Replace the light camp's building path, its values and its single-builder rule. Rebuild the starting world's camp, and one ready-made cottage, from the same parts.

**Exit:** the remaining stage 1 checks pass, and only one way of building exists.

## CON05 — Stage 2: any ground, and a warm home

**Dependencies:** CON04; [heat and materials](heat-and-materials.md) for [CON-N01](../features/construction/README.md#needs-design); [SW17](spatial-world.md) for changed ground. **Chapter:** [site work](../features/construction/site-work.md).

- [ ] Level, cut, raise, slope, ditch and lay paths with real soil. Offer the three ways to build on a slope. Travelers use the changed ground at once.
- [ ] Add footings, raised floors up to 1.5 m with ladders and railings, turf, cob, log and rough stone walls, wood shingles, hearths, chimneys, smoke holes, smoke, locks, keys and the sled. Settle loads, methods to learn, and how much falling turf and stone hurts ([CON-N02, CON-N03 and CON-N19](../features/construction/README.md#needs-design)).

**Exit:** the stage 2 checks pass.

## CON06 — Stage 3: together

**Dependencies:** CON04; the shared-work design in [cooperation](../features/goals-and-intentions/cooperation.md); [CON-N08, CON-N12, CON-N18 and CON-N21](../features/construction/README.md#needs-design). **Chapters:** [homes and settlements](../features/construction/homes-and-settlements.md), [NPC builders](../features/construction/npc-builders.md), [world choices](../features/construction/world-settings.md).

- [ ] Share plans, give and withdraw rights, build together, hand buildings over.
- [ ] NPCs plan, build, help, refuse, live in homes and react to a break-in, with or without a player nearby.
- [ ] [Characters defend their home](../features/construction/damage-and-protection.md#your-character-defends-your-home) with or without their player, within the limits of [CON-L22](../limits/construction.md#con-l22--a-character-who-defends-a-home-without-their-player). This changes the current [logout protection](../worlds/base/lifecycle-and-protection.md#human-logout-and-return).
- [ ] Let someone [ask for a home unused for 30 real days](../features/construction/homes-and-settlements.md#a-home-whose-owner-never-returns): notice, "Keep it", a named successor, packing away and placing again.
- [ ] Apply the world's protection setting, kept-clear places and the rule about other people's buildings. Provide "What changed here?" and "Rebuild as it was".

**Exit:** the stage 3 checks pass, including the break-in with an absent owner in a village, at a lone house with their character inside and at an empty one.

## CON07 — Stage 4: bigger houses

**Dependencies:** CON05, CON06; [CON-N05 and CON-N19](../features/construction/README.md#needs-design) settled first.

- [ ] Add the rule for people who fall with a floor, balcony or bridge before any upper floor can be walked on.
- [ ] Add upper floors, stairs, cellars, hatches, cut stone, brick, tile, slate, hipped, flat and joined roofs, balconies, scaffolding and saved designs.

**Exit:** the stage 4 checks pass.

## CON08 — Stage 5: great works

**Dependencies:** CON07; [CON-N01 for fire, CON-N08, CON-N11 and CON-N15](../features/construction/README.md#needs-design).

- [ ] Add bridges, towers, walkable walls, gatehouses, castles, town projects, fire, asking in words and sharing designs between worlds.

**Exit:** the stage 5 checks pass.

## CON09 — Safety wherever strangers can meet

**Dependencies:** whichever stage first lets strangers reach someone's building.

- [ ] Before that stage opens to strangers, deliver the way-out check, no building onto other people's buildings, careful taking down only for caretakers and people they allow, kept-clear places, no digging under buildings, characters who defend their home, evidence, "Rebuild as it was", and the notice that buildings can be damaged while people are away.
- [ ] Work through every row of [building used to harm others](../features/construction/damage-and-protection.md#building-used-to-harm-others) with two people who are trying.

**Exit:** no known way to trap, seal out or undermine someone remains.

## Not scheduled

[CON-N04, CON-N06, CON-N09, CON-N10, CON-N14 and CON-N16](../features/construction/README.md#needs-design) need a separate decision to design them.

## Maintained records

- [Specification](../features/construction/README.md) · [Technical design](../projects/construction-tech-design.md) · [Values](../worlds/base/construction.md) · [Limits](../limits/construction.md) · [Maintainer index](README.md)
