# Physical combat contact and injuries

| Status | Current progress | Last updated |
| --- | --- | --- |
| Not started | The feature is specified for staged delivery, beginning with arrows. | 2026-11-28 |

A hunter watches a deer turn, takes time to steady a shot, then releases. The deer can step clear while the arrow is in the air. A hit to its moving foreleg can affect the chase. In a fight, a raised forearm can intercept a blow headed toward the chest. A character who hurts their hand can retreat, use their other hand or seek help. Position, timing, equipment and the choices after contact give these encounters their meaning.

## Read by question

| Question | Specification |
| --- | --- |
| What do I aim at? How do skill, time, defense, collateral contact, interruptions and melee swings work? | [Aiming, attacks and interception](attacks.md) |
| What does it mean to hit a calf, hip or hand? What happens when armor intervenes? Who learns about the injury? | [Anatomy, protection and injuries](injuries.md) |
| Which profiles apply in the starting world? | [Bundled world combat rules](../../worlds/base/physical-combat.md) |
| What do Rust and Unreal do? How do they agree during animation changes, work over a delayed connection and stay within the server budget? | [Technical design and qualification](../../projects/physical-combat-contact-tech-design.md) |

## Contract for every physical attack

An attack has an acting character and physical life, an intended action, an aim point or observed subject, a permitted means of delivery and an opportunity to act. Physical inputs include the attack's motion and active time, the other bodies and obstacles that occupy its path during that time, their poses, equipment coverage and material response. The world supplies the allowed actions, body profiles, defenses, material laws, participation rules and injury consequences. Players and autonomous characters inhabit the same physical encounter.

An accepted attempt produces one committed history. That history distinguishes the aim, actual first contact, struck surface, any subsequent layers traversed in the same impact, harm to the actual recipient, and what individual witnesses could perceive. A miss, blocked attempt, interrupted preparation and fully absorbed contact are distinct outcomes. Reloading a world or recovering a delayed command preserves the completed outcome. Lower graphics settings, camera choice and the number of people watching do not change it.

This contract covers physical projectiles, wielded weapons, unarmed strikes and natural weapons on supported bodies. An attack family contributes a path and contact form. A body contributes its own regions. A material contributes its response. This lets a stag's antler strike and a person's thrust use the same rules with different shapes. Environmental damage and illnesses that lack a measured attack contact use their own causes. A world can define a stone creature with uniform material and no organs. It still has a meaningful contact location.

## Delivery and acceptance

| Stage | Playable outcome | Evidence required to accept it |
| --- | --- | --- |
| 1. Arrows | Practice, hunt moving deer, aim deliberately, take cover, guard and suffer location-specific consequences. | In packaged play, show tight and loose groupings, a raised arm intercepting a shot, a clean miss through a visible gap, a moving deer's distinct leg and trunk contacts, a protected hit, an injury with a usable response and a miss caused by intervening cover. Compare the displayed contact to the authoritative result at the same instant. |
| 2. Melee and other physical attack families | A swing, thrust, punch or animal strike can connect, be interrupted, miss or be intercepted during its damaging motion. Other installed projectiles receive the same region/material contact once their attack profiles qualify. | Demonstrate narrow thrust and wide swing paths, a target stepping clear, a shield interposed, an injured hand affecting the next action, an autonomous attack and an encounter with more than one possible recipient. Repeat with different body builds and weapons. |
| 3. Internal injuries | An authored internal region can add a specific consequence to an impact that actually reaches it. | Using the same entry point, demonstrate paths that stop short, pass beside and intersect the region. Show that evidence, care, save/reopen and the cost checks still agree. |

A stage needs the behavior in both chapters for the families it introduces. A stage earns acceptance through ordinary play and the correctness and cost comparisons in the technical design. The first two stages have independent value even in a world without modeled organs. Human play qualification asks whether a player can tell why a shot missed, recognize that protection worked, and find something worthwhile to do after an injury. Record play observations separately from geometric or throughput results.

## Design decisions and outstanding work

| Item | Status | Resolution or evidence still needed |
| --- | --- | --- |
| Location, armor, spread and authority | Decided | Arrows first, then melee, with one shared contact result. The visible aim guide describes possible direction. The actual material path determines penetration and harm. |
| First anatomy and animation set | Decided scope, production open | One rigged human and a deer prove the two distinct body plans. Qualify the intended bodies and motions for each shipped family, including held items and fitted armor. A static illustration cannot demonstrate animated limb accuracy. Detailed play for a character represented that way requires an approved aligned representation before that character qualifies. |
| Tuning for fun and readability | Needs play qualification | Tune game-authored spread curves, protection and functional penalties through ordinary hunting, retreat, melee and care. Skilled quick shots and assisted aim must remain useful. |
| Delayed-view compensation | Experiment, conditional | Begin with one world timeline and immediate input feedback. Adopt an allowance only if the isolated comparison improves displayed aim without invalidating intervening cover or other players' actions. |
| Internal-organ catalogue | Later design | The intersection rule is specified. Choose each body's additional organs, effects, treatments and presentation before enabling them. The heart is the first candidate. |
| Rust cost at scale | Measurement open | Compare equivalent completed encounters on the managed worker and time the packaged client separately. No population or frame-rate result is inferred from the design. |

## Maintained records

[Implementation stages and outstanding checks](../../maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery) · [Limits and rationale](../../limits/combat-and-threat-responses.md#ctr-l07--physical-combat-contact) · [Technical design](../../projects/physical-combat-contact-tech-design.md) · [Skilled action and ordinary controls, ND38](../../projects/action-execution-and-skill-expression-feature-spec.md) · [Threat and animal responses, ND11](../../projects/combat-and-threat-responses-feature-spec.md) · [Recovery and care, ND05](../../projects/recovery-and-care-feature-spec.md) · [Unreal player experience](../unreal-player/README.md).

The [combat research synthesis](../../../archive/02-research/game-inspiration/synthesis/combat-and-encounters.md) and [real-time combat design questions](../../game-ideas/real-time-combat-feel.md) motivate readable commitment, useful quick actions and retreat. The [character-history comparison](../../../archive/02-research/game-inspiration/essays/tactical-rpgs-character-histories-and-commercial-outcomes.md) motivates testing whether an injured character still has something worthwhile to do.
