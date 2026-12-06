# Relationships, feelings and promises

Character authorship follows [evolving history and disposition](../../projects/compelling-characters-feature-spec.md#character-authorship-and-changing-personality): starter Ada enjoys quiet animal observation, without a supply condition or standing camp instruction. Ordinary spoken welcome/refusal reaches cognition; it is not a special social mechanic. [PG02 comparisons](../../verification/cognition-context.md#october-5--unified-experience-and-unprescribed-choices) retain actual choices, failures and limits.

This page owns the bundled world's current social rules and their visible limits. It does not prescribe universal kinship, emotion or obligation laws for the engine. General ownership and privacy remain in [Architecture](../../architecture.md#actor-means-any-living-being), [knowledge](../../knowledge.md) and the [boundary principles](../../engine-and-world-boundaries.md#design-principles-for-every-feature).

**Desired social behavior.** [Goals and intentions](../../features/goals-and-intentions/README.md) governs promises, company, practical help, alliances, truces, social permission and the Journal. The exact phrases, automatic judgments and formal activities documented below describe particular delivered behavior. Ordinary plans depend on each person's understanding and choices. [Immediate exchanges](../../features/goals-and-intentions/property-and-exchange.md) retain exact consent and simultaneous delivery.

The [four people](first-playable-people.md), [their opportunities](../../projects/first-playable-cooperation-feature-spec.md), [implementation design](../../technical/goals-and-intentions/README.md), [earlier technical record](../../projects/first-playable-cooperation-tech-design.md) and [CP01–CP10](../../maintainers/first-playable-cooperation.md) distinguish cast, design and evidence. [Roaming](../../maintainers/first-playable-roaming.md) supplies independent trips and camp discovery. [Survival](../../maintainers/first-playable-survival.md) and [shelters](../../maintainers/editable-shelters.md) supply practical opportunities.

The [bundled social setup](../../../packages/domain/src/worlds/base/social.ts)
sets the importance threshold for retaining unwitnessed events to 8. Current-format
validation requires that finite threshold; it has no additional upper/lower bound.
Ordinary speech has no social enrollment, group expiry or conversation-specific
disconnect grace. The [speech lifecycle](../../narration-and-conversations.md#6-durable-conversation-lifecycle)
retains personally heard evidence, source-owned choices and independent agreements.

The current gift/barter/outing offer lifetime remains 1,800 game seconds. The
selected first-playable profile changes **pending social offers** to a shared
7,200-game-second lifetime under CP02. [CPL02](../../limits/first-playable-cooperation.md#cpl02--pending-offers-and-finite-deadlines)
owns the rationale and unmeasured tuning. Offer expiry is distinct from refusal;
silence grants neither acceptance nor permission.

## Understanding another person

An actor's directional relationship description is its subject knowledge document. **My thoughts and relationships** displays that understanding and edits the same text through Knowledge notepads. One person's revision does not revise the other's view, establish kinship, cancel an obligation or grant possession access. Known/remembered subjects do not automatically become currently visible or targetable. Human-private content stays private even from an in-game creator.

For example, Ada can write that she distrusts Bo while Bo still considers Ada a friend. These are independent interpretations, not friendship scores. The [appraisal/social project](../../projects/completed/appraisal-social-continuity-feature-spec.md) defines the delivered continuity scope; it does not promise that arbitrary prose changes physical behavior.

## Objective family facts

The [family owner](../../../packages/domain/src/worlds/base/family.ts) records biological parent links. A character has zero, one or two recorded parents; missing ancestry is unknown. Self-parentage, duplicates, missing endpoints, different/unknown species, construct ancestry and cycles at any depth are rejected both when editing and when loading current saves. Related parents and shared ancestors are permitted; chronology, reproduction, adoption, partnership and inheritance are not inferred.

**Family** in a character's God-mode controls searches existing characters, previews parent direction and records or deletes a link. The paged inspection computes parents, children, siblings and ancestors/descendants. Full siblings share two parents. Half-siblings share one and both have distinct second parents recorded; otherwise the description explicitly leaves other ancestry unknown. More distant generation counts use the shortest recorded ancestry path. Cousins and social-family roles are not described by this first vocabulary; their omission does not establish unrelatedness.

There are no saved sibling facts. Deleting a link updates computed descriptions but never rewrites memories or personal notes. Writes use current-tree revision checks and permanent command receipts; an old creation retry cannot restore a deleted link. No mistaken status or dedicated family audit is introduced. Death retains the actor and ancestry; future hard actor deletion must handle its explicit link dependencies.

Objective inspection is creator-only. NPCs and ordinary players learn through their existing permitted observations, memories and personal knowledge. Hearing a claim does not certify current parentage. Neither NPC input nor public views automatically receive the objective tree. [General creator-edit policy](../../projects/creator-edit-propagation-feature-spec.md) distinguishes optional memory repair from explicit dependency integrity.

The fixed parent meaning, two-parent rule and relationship wording belong to this compiled bundled-world owner, not generic engine law. [BW16](../../maintainers/base-world.md#bw16--family-authoring-and-inspection) tracks delivery and evidence; [BW05](../../limits/base-world.md#bw05) records limits and growing-query costs.

## Feelings

[Bundled appraisal definitions](../../../packages/domain/src/worlds/base/appraisals.ts) supply fear/discomfort, persistent grief, condition-sustained restlessness and recurring calm examples. Fear and anger are personally interpreted from supplied source-linked evidence through the selected two-stage threat strategy; positive strike damage and projectile contact do not create either automatically. Supported negative body-health effects retain native discomfort. Numeric pacing belongs to the [world defaults inventory](../../limits/base-world.md#bw02) and [decay entry](../../limits/feelings.md#la081).

Installed definitions are not automatic actor enrollment. Kinship and personality prose do not cause grief or enroll restlessness/calm processes by themselves. A valid admitted cause/process is required. Feelings can persist, expire, decay or follow a supported enduring condition through the native owner; they do not force a human's choices.

The mind panel displays permitted current feelings. God authoring exposes qualitative NPC creation/resolution; numeric authoring, reframing and process configuration lack a general editor. [FL13–FL16](../../limits/feelings.md#fl13) distinguish native lifecycle limits from missing UI. [ACT09](../../maintainers/actor-model.md#act09--internal-feeling-process-authoring) records a conditional future authoring slice, without enabling any new default emotions.

**October 18 threat-response integration — mechanical delivery in progress:** the [interpreted threat profile](psychological-reactions.md#interpreted-threat-reactions) replaces both automatic fear producers and installs source-linked anger through the existing appraisal owner. Native injury, pain and urgency remain immediate. [CTR05–CTR08](../../maintainers/combat-and-threat-responses.md) require complete relevant personal context and feasible choices even during work, one cheap relevance/appraisal call, then an independent choice among grounded purposes. The [response catalogue](threat-response-options.md) includes proportionate counterattack, withdrawal, finite pursuit, protection of an actual person and exact optional speech. Fear and anger can coexist; neither forces behavior, grants an action or reveals another person's private state. The route’s independent character and complete runtime qualification remain open; joy and the selected native/emotional-review extensions remain uninstalled.

This combat extension leaves long-term relationship dynamics for later design. Existing directional understanding, permitted memories, promises and voluntarily accepted help retain their owners. A recent hostile occurrence, the Command shortcut's grace, a feeling's decay or a chosen decision to stop chasing does not automatically create friendship, revenge, forgiveness, surrender, consent or a reciprocal relationship change. Current social rules are preserved until an explicitly selected consumer changes them; a speech option cannot silently create an agreement or perform its listener's response.

The [general emotion design](../../projects/emotional-physiology-feature-spec.md) and [EP tracker](../../maintainers/emotional-physiology.md) add bodily reactions and independent reassessment as unimplemented targets. Existing experience-linked and authored grief retain distinct permissions; the selected directly controlled profile adds a separately granted native source-linked loss/reunion rule, without expanding ordinary decision or authored-grief permission. Joy, grief and useful activity can coexist without forced relief, trust or relationship change. [Psychological reactions](psychological-reactions.md) owns the selected profiles; the selected [SA-D01](../../maintainers/decisions/characters-and-evidence.md#sa-d01--psychological-fear-for-controlled-characters) target uses authored native player interpretation, with exact profile rules and qualification owned by emotional physiology.

## Proposed psychological needs and lived motives

The [compelling-character product target](../../projects/compelling-characters-feature-spec.md) requires contact, belonging, enjoyment and chosen solitude to matter alongside bodily needs. Their meaning, causes, satisfaction/recovery and competing priorities must be specified through [CE01–CE03](../../maintainers/character-experience.md), then demonstrated in complete episodes. Existing qualitative understanding and admitted appraisals can supply first consumers. A greeting does not automatically grant belonging, and proximity does not prove affection.

This is accepted direction with open world-content/integration work. It adds no current social meter, automatic feeling enrollment, friendship score or new native effect. [FL19](../../limits/feelings.md#fl19) and [D69](../../../archive/05-project/open-decisions.md#d69--multidimensional-character-experience) retain the proposed scope and choices.

## Spoken promises

A promise is ordinary speech with ordinary hearing, recall and interpretation. “I promise to gather berries” can give the speaker a reason to get berries and the listener a reason to expect them. Each may understand the undertaking differently. They can revise, forget or judge what happened from their own evidence. Gathering, carrying and delivering berries are separate actions. Only their actual results enter the history as things that happened.

Use the [personal Journal](../../features/goals-and-intentions/journal.md) to revisit received evidence or edit a personal aim. [D64](../../maintainers/decisions/world-and-play.md) owns the decision about ordinary promises. [BW17](../../maintainers/base-world.md#bw17--readable-promises-and-commitment-management) owns open play and retained-evidence checks.

## Offering and accepting possessions

A person may **Show** a selected portion of something they possess, give a gift or offer an immediate exchange. Showing discloses only the specified lot and quantity to the selected person. Offering holds nothing in reserve. Other people can bid for the same lot. Keep a pending offer only while the pinned terms can still be fulfilled and the installed deadline allows.

The two parties review **You give** and **You receive** in Trade. The first Agree offers those exact terms. Agree from the recipient completes the swap if current contact, custody, quantities, item condition, contents, continuing work and applicable packing rules allow it. A revised basket is a fresh revision and requires the other person's assent. A temporary inability to complete can leave the offer pending. A trade either moves every agreed lot or leaves both inventories intact. Gifts use an explicitly empty request side. A single-lot gift can merge into an existing eligible stack. Bags move with their exact contents and retain applicable grants only when those grants can travel.

The recipient can decline and the proposer can withdraw the exact terms even after separation. Ending a remembered offer shows only what the person can learn. Each participant receives their own delivery result. Bystanders acquire observable exchange activity through the [event disclosure policy](../../../packages/domain/src/worlds/base/event-disclosure.ts), without access to terms or the contents of either person's pack.

The current world uses barter. The [Trade screen](../../features/goals-and-intentions/property-and-exchange.md#agreeing-to-the-exact-exchange) can warn of a difference greater than 30% of the larger amount when an installed world supplies complete comparable monetary values. Voluntary gifts have their own label. Moving custody leaves declared ownership subject to the applicable property rules. Direct deposit into another person's closed carried inventory is governed by [shared containers and active work](items.md#shared-containers-and-active-work).

[Handover limits](../../limits/base-world.md#bw11) and [implementation](../../maintainers/base-world.md#bw20--consent-aware-handover) own the installed bounds and remaining qualification. [Earlier checks](../../verification/reciprocal-barter.md) cover stale basket and changed contents, two berries for a sling, actual rollback and separate participant/witness accounts. They do not qualify the current two-sided controls or natural trading decisions.

## Delivery and evidence

Current surfaces are summarized in [gameplay availability](../../features/README.md). The creator family editor and owner-only read-only Promises list are delivered within their recorded scopes. Promise amendment/cancellation controls and general feeling-process authoring remain future work; this review does not implement or qualify them. Existing [runtime evidence](../../verification.md) remains scoped to the journeys actually recorded; the reciprocal-barter and missing-belonging reports above qualify only their selected native, database, client and controlled live journeys.

## Maintained records

- Selected first-playable design and delivery: [People profile](first-playable-people.md), [CP01–CP10](../../maintainers/first-playable-cooperation.md), [cooperation limits](../../limits/first-playable-cooperation.md) and [integrated world design](../../projects/first-playable-world-tech-design.md). Selected design completion does not close the delivered-slice qualification below or the broader CE/AG requirements.
- Implementation: [BW16/BW17](../../maintainers/base-world.md#social-playable-slices), [BW20/BW21](../../maintainers/base-world.md#camp-fire-care-and-sharing), [PX02](../../maintainers/parallel-batch-04-expeditions-and-exchange.md#px02--reciprocal-barter), [MY03](../../maintainers/parallel-batch-08-the-missing-belonging.md#my03--independent-witnesses-and-remembered-conduct), [ACT07/ACT08 and ACT09](../../maintainers/actor-model.md).
- Limits and constraints: [base-world defaults](../../limits/base-world.md), [Batch 08 limits](../../limits/parallel-batch-08-the-missing-belonging.md), [feelings](../../limits/feelings.md), [memory](../../limits/memory.md).
- Related contract/design: [appraisal/social continuity](../../projects/completed/appraisal-social-continuity-feature-spec.md), [technical design](../../projects/completed/appraisal-social-continuity-tech-design.md), [missing belonging](missing-belonging.md), [knowledge](knowledge.md).

## Voluntary outings

People use ordinary speech to propose company, a destination or a meeting. Each can choose their own walk, find a route, give directions, wait, leave or stop with the usual actions. Seeing a companion can guide someone’s next step. Separation leaves the remembered destination and directions available under each person's evidence and navigation rules. Arriving records the arriving person's action and observation.

[Cooperation](../../features/goals-and-intentions/cooperation.md) owns gatherings, guiding and shared preparation. [Earlier paired travel](../../verification/voluntary-outings.md) remains evidence for the historical case with installed invitation terms. [CP03](../../maintainers/first-playable-cooperation.md) owns independent behavior and useful company.

## Proposed adult family play

[Generations and family life](generations-and-family-life.md) proposes an optional adult-family encounter with deliberately authored ages and individually permitted shared background. It consumes the objective tree without granting control, private knowledge, household custody, inheritance or automatic affection. Existing starting birth timestamps are not reliable lifecycle ages. The audience choice and reproductive/dependent-care product design are prepared under D16 and [GEN04](../../maintainers/generations-and-family-life.md#gen04--resolve-the-reserved-audience-choice-and-finish-generations); GEN05–GEN07 retain adoption, implementation and qualification. No current family fact or completed BW16 behavior is changed.

## Proposed scoped institutions

[Shared equipment and scoped institutions](shared-equipment-and-institutions.md) extends DG22's optional association with one useful loan, exact owner/depot mandates and willing keeper succession. Membership, individual title, physical custody, delegated authority and return claims remain different facts. A known guest can borrow without joining; departure ends future participation while actual prior claims and agreed returns remain meaningful. Neither fictional office nor family relationship supplies inventory, knowledge, platform or billing powers. [INV-20.5g–l](../../maintainers/inventions-and-world-evolution.md#dg32--shared-equipment-and-scoped-institutions) owns the new proposed consumer; current handover and social facts remain with their owning actions and personal evidence.

## Voluntary combat help

People can ask for help, warn someone, lend supplies, guard or act through their usual abilities. The helper chooses whom to help and what to risk using their own evidence. Each attack still passes the world’s own permission, body and contact checks. Stopping happens through the helper's choice or when there is no reason to start another planned step. Spent supplies, released projectiles, injury and recovery persist under their ordinary owners.

An offer of help or a truce can affect the people who hear about it. No invisible restraint, assignment, permission or notice follows the words. [Cooperation](../../features/goals-and-intentions/cooperation.md) and [CP07](../../maintainers/first-playable-cooperation.md) own the independent choices. [Earlier scoped combat checks](../../verification/rivals-and-contested-ground.md) preserve evidence about exact attack permission, authored defenses and actual native effects.
