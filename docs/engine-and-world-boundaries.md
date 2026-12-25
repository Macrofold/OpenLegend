# Engine and world boundaries

## Spatial substrate and world policies

[Spatial world](spatial-world.md) owns the XYZ/support/query boundary. The first provider supports bounded public planar patches embedded in 3D and finite blockers; the wilderness module supplies the lookout, profiles and native flight route. Keep those content choices replaceable rather than treating every world as a wilderness. Sensory definitions remain replaceable policies consuming geometry; rendering/appearance never admits physical capabilities. Broader provider/profile registration remains EWF/SW work.

**Status: target architecture.** This document defines the intended separation between Open Legend's runtime and the realities built with it. It does not claim that the current implementation already has a general module runtime. [Architecture](architecture.md) describes executable behavior; [EWF delivery](maintainers/extensible-world-foundation.md) tracks the missing shared foundation.

## 1. The product being built

**Open Legend should be an engine for running authored realities, with a strong default reality—not a fixed survival game with an ever-growing collection of mod hooks.**

Build Open Legend first and extract its reusable engine boundaries through playable features. The final architecture is a direction, not an instruction to complete every abstraction before making the game useful. A v1-specific implementation is acceptable when its responsibility, current limitation, and future replacement boundary are explicit.

**Worlds define what exists and how it behaves. The runtime defines how admitted rules are represented, executed, combined, authorized, inspected, and preserved.**

The wilderness game supplies a coherent starting reality, not the permanent ontology of every world. Hunger, sleep, human anatomy, ordinary senses, scalar health, spoken conversation, and one particular model of cognition must not become unavoidable requirements of unrelated worlds. Conversely, extensibility does not authorize arbitrary executable prose, direct database writes, or a different implementation of basic safety in each feature.

The Unreal desktop player and the browser's PlayCanvas renderer and React interface consume scoped views from the same Rust game server. The server keeps world rules, permissions and mutations in their existing owners. Logical modularity does not require an ECS replacement, a repository split, a distributed event broker, or an immediate scripting runtime.

## 2. Four logical layers

| Layer                             | Owns                                                                                                                                                                                     | Does not own                                                                                                        |
| --------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| **Kernel and authority boundary** | Stable identity, current authority generation, ordered admission/commit, reference validity, permission enforcement, bounded execution, durable outcomes, restoration boundaries         | Which species exist, which needs they have, whether magic is possible, or which behavior is interesting             |
| **Reusable runtime services**     | Typed state and contributions, supported queries, scheduling/deadlines, resource transfers, native action execution, observation delivery, bounded controller execution, safe projection | One mandatory set of physiology, sense, learning, or social rules                                                   |
| **Default world systems**         | Wilderness metabolism, body/lifecycle policies, current sight/hearing, native survival priorities, standard cognition/agency, initial materials, crafting, story selection               | Unrestricted platform authority merely because they ship with the product                                           |
| **Admitted world extensions**     | Configurations, definitions, compositions, replacement policies, and eventually restricted algorithms using supported services                                                           | New host privileges, arbitrary code loading, unbounded work, or bypasses of installation/knowledge/permission rules |

These are responsibility boundaries, not a demand for four new packages. A compiled TypeScript implementation can implement a replaceable world system. Data-driven does not mean slow, untyped, or interpreted on every entity every tick.

A **world module** is a coherent group of definitions and policies with declared dependencies. It is not synonymous with a process, repository, plugin downloaded from the internet, or marketplace pack. A pack is a distribution/rights artifact; a module is an execution/composition boundary.

## 3. Fundamental but replaceable

Treat these questions independently:

1. Does the feature ship by default?
2. Is its implementation native/compiled?
3. Is it enabled in this world?
4. Can its parameters or behavior be changed?
5. Who is allowed to change it?
6. Does changing it require a new host capability?

A fast native sight evaluator can be supplied by the host while a world's sense definition selects its range, detection channels, and detail policy. A body model can be essential to the default game without being the only body model the engine can run. Native emergency response can remain immediate while the choice of emergency policy remains world-specific.

The desired boundary is **stable interfaces around replaceable behavior**, not a switch from all hard-coded code to all player-written scripts.

## Editable knowledge boundary

[Knowledge documents](knowledge.md) use reusable owner/subject identity, revision, validation and persistence mechanisms. Their meaning, default quotas and observer naming belong to the [base-world cognition policy](worlds/base/knowledge.md). Seeing an entity does not grant knowledge of its global name; runtime identity is not recognition evidence. Dynamic state is database-backed; YAML holds authored policy only.

## 4. What must remain protected

| Replaceable world rule                                                                      | Non-negotiable runtime boundary                                                                                                                    |
| ------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Health reaching zero causes death, collapse, repair shutdown, or something else             | A lifecycle transition is authorized, consistent, and cannot accidentally duplicate identity or effects                                            |
| Matter/energy require physical sources, or an admitted spell can create them                | Sources, sinks, transfers, and exceptional creation are explicit authorized operations with truthful receipts and bounded host cost                |
| Thoughts are private, or a supported telepathic effect reveals particular fictional content | Access is mediated through explicit disclosure rules and platform grants; no extension gains raw access to secrets or other users' private records |
| A character can forget, have memories altered, or share selected experiences                | Current privacy protections, external accounting, and permission revocation are not rewound or erased by fictional mechanics                       |
| A clock runs quickly, slowly, or supports an authorized fictional rewind                    | Commit order, load-generation fencing, and stale-work rejection remain unambiguous                                                                 |
| Characters value food, social contact, charge, glory, or no persistent goals                | Controllers cannot bypass native action admission, reserve unlimited inference, or seize player input without authorization                        |
| A world supports magical cloning                                                            | Retrying one admitted cloning request cannot execute it twice                                                                                      |

Conservation of ordinary physical energy is a world premise, not a universal platform invariant. Correct attribution and authorization of a supported source operation are runtime invariants. Enabling fantasy is not permission for every proposed effect; the relevant native capability or admitted algorithm must exist.

The runtime also has computational limits. Its current [spatial substrate](spatial-world.md) uses authoritative three-dimensional locations, support surfaces and physical volumes independently of presentation. This design does not promise arbitrary spacetime topology, perfect physical simulation, unrestricted shared minds, or every imaginable organism immediately. A missing primitive remains an explicit host-capability gap.

## 5. A repeatable boundary decision

For every new feature or significant change, answer these questions in its owning design and code review:

1. **Could a coherent world behave differently?** If yes, identify a world-policy or definition boundary rather than scattering the choice through infrastructure.
2. **Can supported mechanisms express it?** Prefer configuration or composition. Do not add a native branch for a named finished invention.
3. **What new computation is genuinely missing?** Add a narrow reviewed service or evaluator only when the existing interface cannot express the necessary work.
4. **What can it read and change?** Distinguish world knowledge, actor evidence, private interpretation, security grants, and actual effects.
5. **What wakes it and how much work can it cause?** Identify the dependencies, execution phase, deadlines and failure behavior. Give the maximum affected work when there is a bound. For an [intentionally uncapped case](limits/README.md), say what grows with the input and what safeguards still apply.
6. **How does it enter and leave a running world?** Define state ownership, initialization, definition pins, active-work compatibility, removal, and save/load treatment.
7. **Does it work through ordinary user and actor surfaces?** New state/actions need scoped inspection, context, discovery, and truthful presentation—not only a field in storage.
8. **What demonstrates the change?** When changing a reusable rule or claiming it works across cases, check a materially different case through the same contract. A machine using charge, for example, can reveal assumptions about human hunger. For new content under unchanged rules, exercise that content through its normal caller. Adding a plant to an existing gathering rule needs a check that someone can gather it. It needs a contrasting case only if the task also changes a reusable rule, claims generality or explicitly requires the comparison.

A negative answer does not prohibit the feature. It identifies the missing layer. Localize a necessary fixed implementation behind a narrow interface rather than pretending it is already generally extensible.

Closed runtime discriminants such as private/system/external scope, admission outcomes, and permission operations should remain closed and validated. World-specific names such as species, sense IDs, attributes, and admitted action families should become registered identities. Replacing every enum with an arbitrary string is not extensibility.

### Design principles for every feature

These principles guide engine design, subsystem design, and implementation review. They do not require every feature to be player-configurable on day one.

| Principle                                                     | Required architectural consequence                                                                                                                                                    |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **P01 — Protect integrity, not one reality**                  | Keep authorization, valid references, commit/receipt semantics, and external accounting protected; let admitted worlds choose their fictional laws.                                   |
| **P02 — Separate mechanism, policy, and content**             | Put efficient reusable operations behind narrow contracts; keep wilderness choices in the default package; put supported variations in definitions.                                   |
| **P03 — Build a playable vertical slice**                     | Prove a real user interaction through state, behavior, observation, UI, and persistence before generalizing neighboring systems.                                                      |
| **P04 — One semantic owner**                                  | A quantity, goal, active effect, or definition has one authoritative owner. Other systems use typed operations or read-only projections.                                              |
| **P05 — Compose meanings, not matching names**                | Reuse explicit interfaces, units, target roles, resource rules, and effect domains. Similar labels do not establish compatibility.                                                    |
| **P06 — Evidence, interpretation, and effects differ**        | A perceived fact, a hypothesis, a goal, an attempted action, and a committed result cannot substitute for one another.                                                                |
| **P07 — No ambient authority**                                | An extension receives only explicitly granted inputs and operations; a new fictional ability does not grant platform privileges.                                                      |
| **P08 — Change dependencies and costs are part of behavior**  | Declare what makes results stale, when work runs, and what bounds it. Do not make extensibility depend on world-wide polling or unbounded callbacks.                                  |
| **P09 — Lifecycle is part of a feature**                      | Creation, ongoing execution, cancellation, replacement, removal, save/restore, and failure must have defined outcomes.                                                                |
| **P10 — Natural language is the primary authoring interface** | The world agent handles supported technical assembly, explains consequences, and asks consequential questions; inspectable technical artifacts remain the executable source of truth. |
| **P11 — Make specificity explicit and local**                 | A fixed v1 subsystem may remain fixed. Mark its intended extension seam, owner, and expansion trigger in its documentation and nearby code, without pretending an interface exists.   |
| **P12 — Prove generality with a different example**           | Use a materially different case when changing a reusable rule or claiming generality, such as touch alongside sight or a nonnumeric disposition alongside a meter.                    |

Apply P07 separately to fictional knowledge and application security. A world may deliberately support telepathy or compulsion through admitted game effects; neither can reach credentials, actual billing, or ungranted human-private data.

### Complete-operation authorization

Resolve permissions against the complete current operation: its actor/site, consumed inputs, dependent materials, released outputs and every affected recipient of a shared record. Access through one participant does not authorize changing another participant's private context. Custody, visibility or permission to visit does not imply editing or material-use rights. Consider all applicable grants rather than treating the first partially matching grant as decisive; combine grants only when the authority owner's contract explicitly supports composition. Authored policy describes permitted fictional operations; it cannot waive platform grants enforced by the authority owner.

Keep the qualifying grant identities/revisions and affected resources before mutation changes the relationships used to establish that permission. Revalidate mutable authority at each real commit after elapsed or asynchronous work, then build the truthful completion record from that admission; do not rediscover its authorization from the already-mutated world. In the [shelter review](verification/editable-shelters.md#delivery-review), detaching cloth removed links to its cords, so checking the resulting world could name a cloth-only grant that had not authorized releasing those cords. Invalid current authority refuses new material effects; earlier committed phases follow their defined interruption rules. Restoration cannot revive revoked rights. Nested selected, learned and confirmed activities, character-generated commands and cognition-selected actions receive the same current operational permission view at execution. Their material/asset permission changes return through the enclosing native result and its existing atomic storage transaction; an offered action, saved activity or model response never carries authority.

Exact approval must bind all effective trusted inputs that can change the approved operation's behavior, authority or real cost, including relevant operator configuration after defaults and overrides are resolved. Derive comparison identity from the owning configuration contract and recheck changed dependencies before a new commit. Private comparison inputs stay server-side; expose only safe, relevant human review details. A public projection alone cannot establish complete dependencies. This does not require hashing every setting when the owner supplies a complete revision/dependency contract; [Batch 07's configuration review](verification/playable-world-creation.md#october-13-requested-complete-change-review) records its deliberate conservative choice.

### Preserve precise history and solve the general cause

Supply the complete committed occurrence, including its physical position, to the recording owner before it clones, persists or distributes evidence. The attributed actor and the location of an effect may differ, as when a released shot reaches a wall. Mutating a returned record cannot repair a copy already retained in history. Verify transition output against stored and restored history through the actual producer. Read-only TypeScript types prevent the assignments they cover; they do not establish deep runtime immutability.

For authoritative game records and receipts, including events, action results, awareness, memory, recall, consolidation and journals, preserve the exact permitted facts their contract requires for their allowed lifetime. These can include identities and attribution, occurrence time/order, quantities and units, before/after values, attempted versus committed effects, failure/cancellation, and source/observation uncertainty. Record actual values after clamping or partial execution. Do not replace “15 to 33” with “improved,” silently round a canonical value, truncate an account, or let a compact summary become the only surviving representation. Precision means retaining what was actually known, not inventing exactness or exposing truth an observer could not perceive.

For optional performance diagnostics, keep only what the measurement needs. A counter for the number of completed saves can increment once per save and discard the input. The save owner still records the actual committed result. Use [measurement guidance](performance/measurement.md#optional-measurement) for diagnostic capture and retention.

Keep deliberate refusal/withdrawal distinct from deadline expiry or automatic invalidation. An observer's account must not assign a choice to someone who did not make it. Carry the actual terminal cause through shared closure/rendering rather than replacing every ending with the same phrase. [The rivals review](verification/rivals-and-contested-ground.md#truthful-help-endings-after-live-expiry--october-14-2026) found an expired unanswered request described as chosen withdrawal, followed by a character repeating that false claim.

Keep authoritative event facts and each observer’s permitted evidence distinct. Native structured facts flow through shared rendering with explicit participants and perspective; arbitrary prose and quoted testimony retain their source and are not silently rewritten into fact. Summaries and compact displays are derived views with source links and explicit coverage. Required decision evidence is selected through the common personal-memory path before optional relevance work. Budget overflow narrows or defers work; it does not silently erase required facts. Existing explicit forgetting, correction, deletion, privacy and retention contracts still apply—this principle does not require infinite retention or universal perfect memory.

Check starting work, continuing committed effects, physical participation and receiving new personal evidence separately against their owning lifecycles and installed world rules. A released effect may continue after its source stops participating, while that source is no longer eligible to observe; a body remaining in physical queries does not prove observer eligibility. Preserve exact source/life attribution without granting fresh knowledge from a historical reference or canceling committed effects merely to exclude an observer. For observation changes, also read [Personal perspective and acquisition](memory-architecture.md#personal-perspective-and-acquisition). Qualify participant loss between commitment and the later effect through both physical consequences and permitted evidence. [The rivals checks](verification/rivals-and-contested-ground.md#controlled-consent-privacy-and-useful-aftermath) caught a released projectile correctly surviving its shooter's death while the corpse incorrectly received new evidence.

When a newly discovered case fails, trace the owner and complete producer-to-consumer path against these principles before adding a local branch, duplicate state or stronger prompt. Repair the missing fact, contract or operation at its owner and check a meaningful failure. For a changed reusable rule or a claim of generality, also check a materially different case under the boundary procedure above. A successful forced experiment identifies a missing link; it cannot establish that the general design works. Reassess the architecture when the repair would bypass an owner or create competing representations. Do not change acceptance to excuse a defect.

### Trace selected world behavior through its consumers

Before changing a selected rule, installation or authored explanation, identify the actual producer and every consumer that independently constructs its meaning: ordinary and inventory menus, entity/equipped shortcuts, NPC choices, grounding/help/schema examples, activity/status descriptions, records, learned activities and restoration. Trace defaults and explicit operator overrides through actual execution as well as startup. Component presence or linked implementation code alone cannot establish installation. A temporary missing prerequisite differs from an omitted capability; each affected consumer uses the same selected owner rather than recreating a bundled fallback.

New definition families also enter the shared compact module manifest through content fingerprints, so same-version edits invalidate learned methods without copying full definitions into bounded method records.

Verify the changed selected meaning through its affected downstream callers, including secondary shortcuts and current wording. For behavior or installation changes, include a materially different supported rule and omission. Preserve historical facts separately from current availability: exact trusted meaning can interpret finished records without granting another attempt, while resumable work needs its current required support. For action records, output bindings or reusable methods, also read the relevant [action-experience contract](action-experience.md). [The October 14 review](verification/world-engine-boundaries.md#requested-full-review--october-14-2026) found these missed consumers after the primary menu/executor already used the selected rules; it supplies examples, not new universal gameplay laws.

For the native simulation, installation is the composition point for compiled world policy. A receiver can supply an observer's real evidence, proof and chronology while an installed interpretation supplies its fictional meaning. The [ordinary-warning recipe](projects/native-runtime-foundations-tech-design.md#93-nrf08--put-grounded-warning-meaning-behind-the-installed-policy) is the designed extraction from a current direct bundled-world dependency. Use this distinction at touched mechanic ports; it does not require a plugin loader or a rewrite of unrelated current-format codecs.

### Delivered selected boundaries

The [current architecture](architecture.md#selected-world-behavior-and-protected-execution) resolves activity/recipe implementations at one trusted composition point and uses exact saved installation for discovery, admission and continuation. Service-specific creation, ranged, material, lifecycle, competence and cognition contracts own the meaning consumed by their shared execution/presentation paths. The shipped creation profile remains finite; bounded definitions select supported computation rather than loading code. [Verification](verification/world-engine-boundaries.md) demonstrates materially different native configurations and current repository continuation; this does not complete EWF03's optional health or EWF09's broader release gates.

### Intentional v1 specificity

Do not scatter placeholder interfaces everywhere. A deliberate fixed implementation is acceptable when:

1. It serves a current playable requirement and uses the existing authority, privacy, time, and save boundaries.
2. The fixed assumption is localized in the owning module or adapter rather than copied into unrelated transport, UI, cognition, and storage code.
3. The owning design identifies **what is fixed now**, **the intended replaceable boundary**, **what evidence or feature triggers extraction**, and **the task owner**.
4. A brief code comment at the important boundary links to that design and owner. It states a current limitation and intended extension, not a historical development diary.
5. Before another feature relies on the fixed assumption as universal, its developer either uses the seam or extends it in the owning subsystem.

Example comment pattern—not a required filename or an instruction to claim the target exists:

```ts
// Default-world policy, not a universal actor requirement.
// Current seam: the installed body policy owns recovery/thinking thresholds;
// installed attributes and status definitions own meters and ongoing rates.
// Target: docs/engine-and-world-boundaries.md#intentional-v1-specificity.
// General physiology and rule composition remain with EWF03/SC.
```

Keep detailed work in the focused tracker. Do not create an independent permanent “architecture debt” checklist in every spec or mark every literal constant as a future extension. A clearly unsupported capability is better than a nominally generic interface with hidden special cases.

## 6. Attributes, needs, traits, skills, and bodies

### Semantics before meters

The same storage mechanism may support multiple types, but their meanings differ:

| Concept                    | Appropriate starting model                                                                                             |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Fullness or battery charge | Reservoir with bounds, rates, replenishment, and transition policies                                                   |
| Temperature or mass        | Quantity with units, precision, applicability, and conversion rules                                                    |
| Character skill            | Proficiency at an activity, with explicitly supported action effects and any required knowledge or other prerequisites |
| Trait                      | Category, disposition, structured value, or bounded narrative description                                              |
| Empathy                    | Interpretation/behavior disposition unless the world deliberately defines a numerical mechanic                         |
| Health                     | A body-model value or derived condition summary; not universally a mandatory scalar                                    |
| Psychological need         | State with declared satisfaction mechanisms and controller relevance, not necessarily a physical resource              |

A bar is a projection of state. A useful new mechanic includes its state contract, update rules, effects, observation policy, controller meaning, available responses, and presentation. Its name alone grants none of these.

Use sparse components and shared definitions. Do not add every possible attribute to every entity. Missing, unknown, not applicable, and unsupported remain distinct under the [declaration property contract](../archive/07-technical-architecture/declarations-and-evolution.md#definition-and-property-contracts).

Default physiology must consume the same supported mechanisms available to eligible world definitions. It may use optimized storage and native code, but cannot rely on hidden writable copies of generic state. Other systems submit contributions through the owning mutation interface; they do not edit a second `health` or `energy` value.

The current finite implementation uses sparse passive meters, installed status rates and an exactly pinned body policy for recovery, consumption, lifecycle outcomes and background-thinking eligibility. Raw bodily health has one owner; its optional meter converts between body points and the installed range. The [survival verification](verification/world-configured-survival.md) exercises the bundled rules and a whole installed world without food, energy or dreaming. This establishes those supported consumers, not a general body solver, arbitrary rule composition or a world-package loader.

**Accepted remaining target:** Health itself must be an optional world-owned body model, not mandatory engine state. A world may use hunger directly as its survival condition or use a different condition entirely, without a hidden health scalar. The runtime supplies validated state changes and lifecycle transitions; the selected world model determines what sustains a body and when it becomes incapacitated or dies. [EWF03](maintainers/extensible-world-foundation.md#ewf03--extract-default-body-and-need-policies-through-real-consumers) owns the extraction and whole-world qualification.

### Authoring permission is a separate question

The accepted player-designed-stat policy currently restricts creation of new stats to god mode. The default NPC invention lock and player lock remain governed by [invention governance](../archive/03-design-proposals/invention-governance-and-ownership.md). Generalizing the runtime does not open those permissions, change their defaults, or authorize paid work.

A player may use a mechanic without being allowed to define it. An actor may propose a method without being allowed to install it. An engine developer can add a host operation without making it available to ordinary world authors.

## 7. Senses and observations

Vision and hearing are default sense implementations, not the full definition of perception. A sense combines:

- a supported candidate/query or propagation mechanism;
- a world-specific receiver and source interpretation;
- an actor-scoped observation projection.

Contact sensing can use a supported contact/proximity primitive. An electromagnetic game sense can use declared emitter/material response and a bounded propagation evaluator. A detailed field solver would be a separate host capability, not something a free-text sense description creates.

Do not require every observation to identify an entity at an exact point. Valid observations can concern an unidentified sound, a contact surface, a region, a direction, a field intensity, or an explicitly authorized non-spatial relationship. Detail can include detection, localization, classification, recognition, and intelligibility; it need not be one global near/medium/far integer.

Source descriptors may be shared; observer recognition, relevance, and evidence remain receiver-specific. Source properties can be inherited or derived from material/species/active-process definitions. A new sense does not require adding a new explicit field to every object.

[EPR](events-perception-and-reactions.md) continues to own exposure episodes and reaction intake. The [sensory design](../archive/07-technical-architecture/perception-and-attention.md) owns geometry, fidelity, and disclosure of sensory facts. A new sense plugs into those contracts; it does not introduce another event bus or another copy of actor awareness.

## 8. Minds, agency, and behavior

The existing memory and agency designs are the standard cognition package. They remain authoritative for that package, but are not a claim that every organism must have autobiographical text, goals, verbal thoughts, or speech.

Keep these boundaries distinct:

- physical capability and safety;
- controller choice;
- observed evidence;
- private beliefs and feelings;
- maintained intentions and plans;
- social obligations;
- proposed effects and actual outcomes.

The [agency specification](agent-agency.md) and current native response contract support a bounded `operations` array, including an empty response and repeated supported operation kinds. Preserve that one admission/receipt owner; do not reintroduce a single `talk`/`act`/`think` slot or treat the current operation-count bound as a universal engine ontology. Provider JSON constraints remain adapter concerns; native capability, dependency and authority checks remain mandatory.

A new need should supply a bounded meaningful concern to a compatible controller. A new sense should provide permitted evidence. A new action should expose discoverable, typed affordances. None should require its name to be added to every prompt or scheduler branch.

The initial physical executor remains the agency contract's single work lane. Multiple simultaneous limbs, mouths, or effect channels are future supported capabilities, not inferred from an operations list. Preserve explicit cancellation, interruption, resources, and actual completion evidence.

A thought does not automatically change matter. A supported telekinetic mechanic may connect an explicitly admitted mental act to a native force/effect. Similarly, a future shared-memory organism requires a declared sharing policy and access boundary; it cannot read a database of other minds directly.

General model knowledge may supply hypotheses under the agency policy. Hypotheses are not fabricated observations, learned techniques, hidden-registry access, or executable mechanics. This architecture introduces no new mandatory technology-era or intelligence gate.

### Shared callers, distinct authority

Shared mechanics do not require identical minds, permissions or decision procedures. Each caller uses the applicable existing owners with its actual scope and provenance:

| Caller                                | Choice and permitted information                                                                                                                   | Shared execution boundary                                                                                                                                          |
| ------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Human controlling a character         | The human selects an exact offer or supplies intent using the character's permitted world view. An exact choice needs no model deliberation.       | Ordinary invocation, current control and mechanical admission, work transitions and receipts; human provenance remains intact.                                     |
| Embodied autonomous character         | The installed controller uses that character's permitted evidence and granted cognitive capabilities.                                              | The same supported action owners, with optional private/communicative operations under [agency](agent-agency.md). Thought does not grant an effect.                |
| Native creature or machine controller | Installed native policy uses its declared inputs and capabilities; autobiographical memory, goals, speech and paid cognition are optional.         | Applicable movement, resource and effect owners; no second writer or implied human body.                                                                           |
| Out-of-world authoring assistant      | Separately granted investigation and authoring access, as defined by [World Agent scope](world-agent-runtime.md#2-world-agent-versus-inhabitants). | Existing inspection, definition, approval and mutation owners. Broader read access grants neither actor knowledge nor unrestricted writes, spending or disclosure. |

Transport and presentation adapt these owners; they do not create another capability registry, permission system or execution path. [Prepared choices](action-capabilities.md#prepared-choices-and-prospective-work-transitions) preserve ordinary action meaning across applicable callers without making every caller use the character's decision pipeline.

## 9. A ladder of power, not a new taxonomy

Use the existing [G0–G3 classification](../archive/07-technical-architecture/declarations-and-evolution.md#generation-levels-and-executable-references):

- G0 expresses speech, interpretations or plans through existing actions and supported outcomes. A character can propose lighting a fire without defining a new fire rule.
- G1 configures or composes supported behavior through typed definitions, such as a material or recipe. It can combine registered state, predicates, effects and processes where the interpreter supports them.
- Introduce a bounded new algorithm as G2 only when an isolated execution interface is implemented and qualified.
- Add a host primitive, privilege, storage interpretation, or incompatible runtime change through G3 engineering.

A touch sense may begin as native code, later become configurable, and eventually accept an isolated custom evaluator. Its subject matter does not permanently fix its extension tier.

A sandbox limits access and resources; it does not prove plausible physics, fairness, useful gameplay, or complete dependency declarations. Validation, world-premise compliance, composition tests, and player experience remain separate concerns.

### Reusable content at several scales

Player-generated content can be a material, object definition, action, effect, target selector, reusable interaction template, organism, sense, controller policy, subsystem, or module bundle. A pack can distribute any permitted combination of those; an instance in a live world is separate from the reusable artifact.

A reusable template exposes deliberate variation points. One creator can publish a bounded “select targets and apply an effect” construct; another can bind its effect, target predicate, cost, and supported lifetime policy. A third may publish a partially specialized variant with some choices still exposed. That does not require code generation when the composition is already expressible through supported operators.

This is a dependency graph, not one mandatory inheritance hierarchy. Define explicit ports, compatible substitution, and pinned dependencies. Do not copy a whole subsystem merely to change one permitted parameter, and do not assume every effect has a duration. The [runtime composition contract](../archive/07-technical-architecture/world-module-runtime.md#reusable-constructs-and-specialization) defines the technical boundary. Pack rights and distribution remain governed by the existing invention/ownership owner.

### Natural-language authoring with inspectable mechanics

The world agent is the normal bridge from player or creator intent to supported world artifacts. A creator should be able to say “Make blind creatures that sense only by touch,” inspect a plain-English proposal, select meaningful tradeoffs, and receive a usable supported result without hand-editing schemas or scripts.

The agent discovers permitted existing constructs, proposes sensible defaults, identifies missing host capabilities, authors the smallest dependency-closed change, invokes validation, and explains what was actually installed. It asks about consequential ambiguity—such as whether known locations remain remembered—not internal table names or routine serialization choices. It does not silently reduce “touch only” to ordinary vision with a darker screen.

The same authorized artifact can be inspected or edited technically. Chat, forms, and raw editing are views into the same versioned draft/validation/activation path, not separate rule authorities. Natural language abstracts technical labor, **not** permissions, costs, uncertainty, or evidence of success.

Detailed workflow and presentation belong to [World agent and workshop](../archive/03-design-proposals/world-agent-and-workshop.md) and [UI design](ui-design-brief.md). The world agent is an authoring/control surface; it is not the per-tick execution engine and is not automatically an omniscient NPC mind.

## 10. The practical foundation

The initial architecture should enable a small number of substantially different cases without modifying generic infrastructure for each one:

- Preserve the existing human wilderness physiology and actions through default-module adapters.
- Add a non-human charge or lunar-reserve mechanic, with a real replenishment action, scoped context, and a meter only when appropriate.
- Express current vision and hearing through sense descriptors, then add one non-visual sense using an already supported query primitive.
- Expose registered action metadata to player discovery, NPC suggestions, and agency resolution without duplicating admission logic.
- Capture the installed module versions and their authoritative state in current-format saves.

These are architectural proof cases, not mandatory new launch content. A full magic system, custom controller editor, general scripting runtime, and marketplace do not block the first proof.

The [extensibility roadmap](extensibility-roadmap.md) sequences these capabilities without becoming a second task tracker. [Worked examples](extensible-world-examples.md) anchor ambitious future behavior and identify the prerequisites for each example; they are not additional launch commitments.

Retain the current native update order while extracting interfaces. Changing every subsystem to simultaneous start-of-step evaluation is a separate behavior change requiring dedicated evidence, not a harmless module refactor.

## 11. Ownership

This document owns the conceptual engine/world boundary and the extension decision procedure. It does not own all subsystem contracts.

| Owner                                                                                                                   | Responsibility                                                                                                             |
| ----------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| [World-module runtime](../archive/07-technical-architecture/world-module-runtime.md)                                    | Shared registration, composition, interfaces, resource contracts, and cross-subsystem lifecycle requirements               |
| [Declarations](../archive/07-technical-architecture/declarations-and-evolution.md)                                      | Mechanical property meaning, G0–G3, admission, active-definition/version lifecycle, and state-owner contribution semantics |
| [Agency](agent-agency.md) and its runtime contract                                                                      | Decision composition, intentions, physical plans, and actor-side invention continuation                                    |
| [EPR](events-perception-and-reactions.md) and sensory design                                                            | Stimulus scope, perception identity, sensory fidelity, episodes, and reaction intake                                       |
| [Memory](memory-architecture.md), [Narration](narration-and-conversations.md)                                           | Their respective default behavior, data, privacy, and presentation contracts                                               |
| [Save/load](save-and-load.md), data, performance, and governance owners                                                 | Existing operational, permission, integrity, and measurement boundaries                                                    |
| [EWF tracker](maintainers/extensible-world-foundation.md)                                                               | Missing common foundation and integration demonstrations only; existing subsystem task IDs remain authoritative            |
| [Extensibility roadmap](extensibility-roadmap.md)                                                                       | Capability sequence and evidence gates, not task bodies or progress status                                                 |
| [Worked examples](extensible-world-examples.md)                                                                         | Illustrative target behaviors and cross-subsystem failure cases, not competing specifications                              |
| [World agent and workshop](../archive/03-design-proposals/world-agent-and-workshop.md) / [UI brief](ui-design-brief.md) | Natural-language authoring workflow, review decisions, and progressive technical inspection                                |

Development compatibility follows the [root policy](../AGENTS.md#development-save-policy). Live definition activation and current-format continuity remain the separate contracts described above.

## Selected shelter consumer

The flat flexible-bay engine computes finite attachments, clearances, part transitions and layered coverage. The base world authors its material roles, physical material classification, dimensions, sockets, work times, condition/moisture laws, kit, builder site and player wording once in `packages/domain/src/worlds/base/canopies.ts` and `canopy-scene.ts`. Server and client consume those definitions; no engine layer supplies a second cloth size, Sleep reward, roof strength or weather penalty. Existing objects/equipment, spatial navigation, state contributions, operational authority and rest own their effects. [Current profile](worlds/base/editable-shelters.md), [implementation contract](projects/editable-shelters-tech-design.md) and [evidence](verification/editable-shelters.md) limit this delivery to the selected flat canopy/two-bay loop. The proposed [construction design](features/construction/world-settings.md#is-it-engine-or-world) answers the boundary questions for larger buildings.

## Selected stealth, awareness and surprise consumer

**Integrated design; runtime implementation and qualification remain open.** The [shared contracts](projects/stealth-awareness-tech-design.md#ownership-and-dependencies) compose the existing perception/experience, identity/knowledge, spatial/action, appraisal/effect, encounter, clock, save and projection owners. Native admission, original cause identity, acquired evidence boundaries, exact life references, privacy and coherent incomplete-work handling are reusable mechanisms. No parallel knowledge store, threat system, action lane or emotion scheduler is selected.

The installed world defines sensory channels and their physical laws, receiver/body freedoms, familiarity/recognition inputs, reaction susceptibility, emotional mechanics, relevant preparation and surprise damage. The bundled world selects Perception for its human visual and recognition policies, bounded canonical visual sampling, the provisional three-normal-second startle and an authored 2× initial surprise multiplier. The attribute is installed when either selected policy needs it, independently of memory/cognition. Acoustic detection retains its separate authored hearing law. Those choices do not make heads, human sight/hearing, fear, Perception or that multiplier engine requirements. Rendering and generated language cannot install a capability or establish observer knowledge. [SA00, A–G and SAD-I](maintainers/stealth-awareness.md) retain the design/implementation split and exact ownership. [SA-D01](maintainers/decisions/characters-and-evidence.md#sa-d01--psychological-fear-for-controlled-characters) selects world-authored native rules for controlled-character psychological creation/review from personally admitted evidence, with compatible retained appraisals remaining applicable. Exact profile rules and runtime qualification remain with the emotion owner; no background AI interpretation or forced player action is authorized.
