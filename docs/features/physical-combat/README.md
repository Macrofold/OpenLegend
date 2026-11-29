# Physical combat contact and injuries

| Status      | Current progress                                                                                        | Last updated |
| ----------- | ------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | The opt-in trial includes fitted arrows, regional wounds and weapon sweeps, with qualification ongoing. | 2026-11-29   |

A hunter watches a deer turn, takes time to steady a shot, then releases. The deer can step clear while the arrow is in the air. A hit to its moving foreleg can affect the chase. In a fight, a raised forearm can intercept a blow headed toward the chest. A character who hurts their hand can retreat, use their other hand or seek help. Position, timing, equipment and the choices after contact give these encounters their meaning.

## Read by question

| Question                                                                                                                                  | Specification                                                                               |
| ----------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| What do I aim at? How do skill, time, defense, collateral contact, interruptions and melee swings work?                                   | [Aiming, attacks and interception](attacks.md)                                              |
| What does it mean to hit a calf, hip or hand? What happens when armor intervenes? Who learns about the injury?                            | [Anatomy, protection and injuries](injuries.md)                                             |
| Which profiles apply in the starting world?                                                                                               | [Bundled world combat rules](../../worlds/base/physical-combat.md)                          |
| What do Rust and Unreal do? How do they agree during animation changes, work over a delayed connection and stay within the server budget? | [Technical design and qualification](../../projects/physical-combat-contact-tech-design.md) |

## Contract for every physical attack

An attack has an acting character and physical life, an intended action, an aim point or observed subject, a permitted means of delivery and an opportunity to act. Physical inputs include the attack's motion and active time, the other bodies and obstacles that occupy its path during that time, their poses, equipment coverage and material response. The world supplies the allowed actions, body profiles, defenses, material laws, participation rules and injury consequences. Players and autonomous characters inhabit the same physical encounter.

An accepted attempt produces one committed history. That history distinguishes the aim, actual first contact, struck surface, any subsequent layers traversed in the same impact, harm to the actual recipient, and what individual witnesses could perceive. A miss, blocked attempt, interrupted preparation and fully absorbed contact are distinct outcomes. Reloading a world or recovering a delayed command preserves the completed outcome. Lower graphics settings, camera choice and the number of people watching do not change it.

This contract covers physical projectiles, wielded weapons, unarmed strikes and natural weapons on supported bodies. An attack family contributes a path and contact form. A body contributes its own regions. A material contributes its response. This lets a stag's antler strike and a person's thrust use the same rules with different shapes. Environmental damage and illnesses that lack a measured attack contact use their own causes. A world can define a stone creature with uniform material and no organs. It still has a meaningful contact location.

## Delivery and acceptance

| Stage                                       | Playable outcome                                                                                                                                                                                                                 | Evidence required to accept it                                                                                                                                            |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Arrows                                   | Practice, hunt moving deer, aim deliberately, take cover, guard and suffer location-specific consequences.                                                                                                                       | A hurried group is wider than a settled one. The same shot can hit a raised arm, pass through the gap after it moves, or meet cover. A wounded deer can change the chase. |
| 2. Melee and other physical attack families | A swing, thrust, punch or animal strike can connect, be interrupted, miss or be intercepted during its damaging motion. Other installed projectiles receive the same region/material contact once their attack profiles qualify. | A defender can step clear of a thrust or intercept a swing with a shield. A hand wound can change the next action for a player or NPC.                                    |
| 3. Internal injuries                        | An authored internal region can add a specific consequence to an impact that actually reaches it.                                                                                                                                | Only a path that reaches the internal region can produce its specific injury. The shooter learns the outcome only through permitted evidence.                             |

Judge the hunt and melee encounter in ordinary play. Can the player distinguish a hurried miss from a shield interception? After an injury, can they choose another worthwhile action or get care? The [technical qualification](../../projects/physical-combat-contact-tech-design.md#cost-delivery-and-acceptance) measures collision agreement and cost separately.

## Open design and qualification

| Item                   | Status                            | What settles it                                                                                                                                                                                               |
| ---------------------- | --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Body and animation fit | Production and qualification open | Prove one rigged human and one deer during ordinary play. An illustrated character needs an approved aligned representation before its animated limbs qualify.                                                |
| Bow and injury tuning  | Play qualification open           | Compare quick assisted fire with holding the bow while following moving prey with the pointer. Check deliberate neutral release, retreat and care. A second quick shot starts with fresh spread.              |
| Delayed aiming         | Conditional experiment            | Measure the current-time release on delayed connections. Consider compensation only if the observed mismatch hurts play and the experiment respects cover, witnesses and other players' actions.              |
| Internal organs        | Later design                      | Choose each body's supported organs, effects and care or lifecycle outcome before activation. The heart is the first candidate. Whether penetration could use a chance-based vital-injury outcome stays open. |
| Rust cost at scale     | Measurement open                  | Compare equivalent completed hunts and crowded fights on the managed worker.                                                                                                                                  |

## Maintained records

[Implementation stages and outstanding checks](../../maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery) · [Limits and rationale](../../limits/combat-and-threat-responses.md#ctr-l07--physical-combat-contact) · [Technical design](../../projects/physical-combat-contact-tech-design.md) · [Skilled action and ordinary controls, ND38](../../projects/action-execution-and-skill-expression-feature-spec.md) · [Threat and animal responses, ND11](../../projects/combat-and-threat-responses-feature-spec.md) · [Recovery and care, ND05](../../projects/recovery-and-care-feature-spec.md) · [Unreal player experience](../unreal-player/README.md).

The [combat research synthesis](../../../archive/02-research/game-inspiration/synthesis/combat-and-encounters.md) and [real-time combat design questions](../../game-ideas/real-time-combat-feel.md) motivate readable commitment, useful quick actions and retreat. The [character-history comparison](../../../archive/02-research/game-inspiration/essays/tactical-rpgs-character-histories-and-commercial-outcomes.md) motivates testing whether an injured character still has something worthwhile to do.
