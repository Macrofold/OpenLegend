# Compelling characters — integrated product and behavior specification

| Status      | Current progress                                                                                                                                   | Last updated         |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- |
| In progress | Bounded PG02 behavior, model-specific formats and one complete controlled assessment are delivered, with broader character reliability still open. | 2026-12-09 20:07 EST |

**Accepted product direction, October 3, 2026; proposed delivery choices.** Mike requires multidimensional characters whose embodied experience, inner life, attention, choices and consequences work together. This is a product-design assignment, not permission to implement or run paid experiments. The authorship clarification is developed in the [scoped technical design](compelling-characters-tech-design.md). [Emotional physiology and adaptive reappraisal](emotional-physiology-feature-spec.md) specifies the selected general emotion system; broader psychological-needs mechanics and automatic personality development remain separately scoped. Existing implemented foundations and their unfinished acceptance retain their recorded status.

This project is the early character-experience part of [DG02](../maintainers/needs-design.md#dg02--one-resident-who-follows-through). [Continuing lives](continuing-lives-feature-spec.md) owns activity and later unattended-world behavior; [memory](../memory-architecture.md), [agency](../agent-agency.md), [social continuity](completed/appraisal-social-continuity-feature-spec.md) and the authored world retain their established contracts. The [perspective and inner-life essay](../../archive/03-design-proposals/character-experience-and-inner-life.md) preserves the philosophical ambition, research and qualifications behind this design.

## Character authorship and changing personality

**Accepted owner clarification, October 4, 2026.** Author the person and the world circumstances that cognition can interpret; do not author the character’s decision procedure in biography, traits, dispositions, memories or hidden prompts. This boundary applies to character creation/editing, behavior experiments, default residents, generated characters, personality change and cognition/context work. It is not limited to the bundled resident or to TypeScript conditionals: natural-language instructions can prescribe behavior too.

Backstory records explicitly authored personal history; personality, values, interests and dispositions describe the person's current tendencies. These can develop through lived experience and accepted self-understanding, and can also be changed through authorized creator edits. “Relatively persistent” does not mean immutable or continually reset from a seed. Keep the historical experience distinct from a later reinterpretation of it. A preference influences a choice without requiring it or proving satisfaction.

Reasonable elaboration of sparse pre-game history is acceptable for now. It must remain compatible with established history, attribution, time and knowledge permissions; it cannot establish that an action in the running game occurred. The [observed elaboration limitation](../memory-architecture.md#3-one-compact-model-facing-context) remains relevant when judging memory use. A richer pre-game-history system is a separate future consideration, not a prerequisite or a selected new mechanism here.

When authored history says two existing people already know each other, bind that acquaintance through their observer-specific knowledge/recognition owner as well as the prose. Naming a companion in a biography does not identify a perceived body to cognition. Verify each person's actual decision context and an uninformed visitor's view; do not fabricate remembered events or grant everyone the same knowledge. The [Watchpost correction](../verification/rivals-and-contested-ground.md#healthy-controlled-follow-up-and-consent-correction--october-13-2026) demonstrated this gap. This section is already required by the root character-authorship route.

| Meaning                                                | Appropriate owner and boundary                                                                                                                                                                              |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| “Enjoys watching animals and quietly observing”        | Authored/current disposition; a possible reason to act, with no required occasion, target or sequence.                                                                                                      |
| “After supplies are full, stop work and watch animals” | Prescribed behavior even if phrased as a preference; exclude it from personality/biography and diagnostic success claims.                                                                                   |
| Current camp, location, possessions or stock level     | Actual world state and permitted perception/knowledge; never permanently asserted by the biography. A historical camp experience may belong in backstory or memory with its time/source clear.              |
| Opening-incident beliefs or recent memories            | First-person editable beliefs (`# Beliefs`, which reflection can revise after resolution), never permanent biography or default `initialGoals`; origin metadata stays separate from the first-person prose. |
| “I intend to prepare cord for this repair”             | A character’s current chosen goal/plan, formed and revised through cognition; it is not a creator-installed personality rule.                                                                               |
| A creator deliberately seeds a scenario intention      | Explicit scenario setup using the existing goal owner, labeled as an intervention; it cannot qualify independently formed motivation.                                                                       |
| A person invites, refuses or changes their mind        | Ordinary perceived speech and cognition with existing actions; no phrase-triggered social script or automatic belonging reward.                                                                             |

Use a counterfactual review: move the person elsewhere, remove the camp, vary possessions, resolve the opening incident, or supply a competing concern. Does the authored text still describe that person, or does it require a particular next action or assert a stale circumstance? Concrete past places are legitimate biography; transient present-tense world facts and opening-incident memories belong in current state or editable `# Beliefs` so the character can revise them after the situation changes. Never inject technical authoring labels into model context, claim knowledge of uninspected container contents, or include conditional reaction instructions (such as confessing, thanking, or leaving a note) ([missing-belonging review](../verification/parallel-batch-08-the-missing-belonging.md#1-mechanical-validity-privacy-and-persistence-continuity)). Authoring the world’s initial camp is legitimate but does not make it permanent character identity. Diagnose poor stopping through actual evidence, chosen goals, available actions and reconsideration before adding content tailored to produce the desired trajectory. A successful experiment using a prescribed rule is diagnostic, not product acceptance.

A **goal** is an explicitly represented chosen objective with its existing lifecycle. A **plan** is admitted work intended to pursue an objective. “Reason to act” describes the character’s interpretation of a current need, preference, belief or commitment; it is not another stored purpose object, meter or scheduler. Reconsideration means deciding, using current permitted evidence, whether to continue, revise, suspend or abandon an intention. “The reason ended” means that its supporting situation changed—for example, an actual meal relieved hunger or another person declined contact—not that an action label automatically fulfilled a goal. Existing cognition triggers already provide opportunities to make that decision; a trigger does not guarantee good judgment.

### Required combat behavior without prescribed decisions

**October 17 selected extension, not runtime evidence.** The [combat and threat response project](combat-and-threat-responses-feature-spec.md) requires the ordinary able, informed Ada to independently begin a physical counterattack after an unprovoked punch. This is a required behavioral acceptance of her coherent authored disposition, actual context and complete choices. It does not permit an Ada-name branch, forced goal, omitted alternative, conditional biography instruction or model-directed strike to pass as voluntary behavior. [The world profile](../worlds/base/threat-response-options.md#4-initial-ada-disposition-and-required-behavior) owns the selected assertiveness and ordinary baseline; [CTR10](../maintainers/combat-and-threat-responses.md) owns its independent qualification and impossible/uncertain counterfactuals. The broader CE flows continue to permit other meaningful choices; that flexibility cannot silently weaken this selected baseline to a speech-only or flee-only pass.

The new route supplies relevant choices while busy, interprets source-linked fear/anger with current personal meaning, and triggers new consideration when the assailant withdraws or a finite commitment ends. Its two Decision API stages reuse the existing evidence, appraisal, action and agency owners. New goals and continued pursuit remain actual choices. Longer-term relationship development stays deferred; a short hostility/control preference is neither a relationship score nor forgiveness. The initial authored changes apply to new world content, not silent resets of accepted saved personalities.

### Startle, interpretation and voluntary response

**Accepted general emotion design; implementation pending.** [Emotional physiology and adaptive reappraisal](emotional-physiology-feature-spec.md) separates native bodily reaction, source-linked private interpretation and derived read-only mechanical effects under the [binding stealth contracts](stealth-awareness-tech-design.md#emotions-and-reconsideration). A person can be afraid and still fight, protect someone, investigate, keep working or flee. Native animals retain their own supported controller without requiring memory or a model call; a suspicious sound does not force a reasoning person to turn.

Genuine warning and preparedness can prevent surprise without identifying an attacker; familiarity alone does not prepare someone for betrayal. Appraised fear can remain after short bodily startle fades. The selected base world takes the strongest applicable fear contribution for attack accuracy and newly admitted evasive reach, retaining each concern's separate meaning. An admitted evade keeps its path, endpoint, speed and duration; ordinary running and fleeing speed are unchanged.

An independently selectable **emotional-review** can reconsider supported feelings without a thought, speech, goal or physical action. It follows the [existing-cause reassessment contract](emotional-physiology-tech-design.md#ep-c04--reassessment-algebra-and-admission); unchanged feelings need no perpetual review or lifetime renewal. Review does not select conduct, expose an unknown threat or set another person's private state.

The [authored world policy](../worlds/base/psychological-reactions.md) defines the supported emotions and effects. Joy can make a discovery or reunion significant without a combat bonus; qualitative grief can coexist with enjoyment and ordinary competence without a fixed recovery deadline. Explicit composure and bodily susceptibility bindings can affect reactions; courage, temperament and coping influence personally grounded interpretation and choices. Descriptive personality text does not install mechanics or command conduct.

The selected [SA-D01](../maintainers/decisions/characters-and-evidence.md#sa-d01--psychological-fear-for-controlled-characters) target gives directly controlled characters world-authored native emotional interpretation from their own admitted evidence, preserving compatible retained appraisals and their lifetimes. Native bodily conditions apply equally; no AI interpretation or forced player action is authorized. [Emotion delivery](../maintainers/emotional-physiology.md) and [shared integration](../maintainers/stealth-awareness.md) retain implementation and qualification separately from this accepted design and existing PG02 evidence.

### Shared evidence and personal perspective

For cognition or choices using scoped body/action descriptions, read [Spatial context boundary](../memory-architecture.md#spatial-context-boundary) and verify the actual projected caller; omitted private native fields must not erase permitted observed preparation.

Memories remain the unified record of experienced events. A relevant action result must not disappear from a decision merely because optional similarity/relevance retrieval omitted it. Prefer a required, bounded selection of the existing source-linked personal experience through the same retrieval and presentation path, deduplicated with optional recall. Current body state and executable plan/goal state remain authoritative in their own owners: a remembered meal is not the current fullness value, and a remembered intention cannot authorize or reconstruct execution. Do not create a second narrative history as a workaround for retrieval failure. The [technical design](compelling-characters-tech-design.md#one-experience-path-and-required-outcomes) describes the implemented unified selection and its bounds.

Personal perspective is a shared system responsibility, not a convention each description writer must remember. Producers provide the person acting, person affected, memory owner/viewer, acquisition/source, time and structured facts where supported. Shared presentation chooses self/other wording and observer-permitted names; self wording is used only when the viewer is that person. Preserve quoted speech verbatim and distinguish observation, testimony, inference and imagination. Freeform authored/model prose cannot be made truthful by pronoun replacement. The existing [personal-memory contract](../memory-architecture.md#personal-perspective-and-acquisition) remains authoritative; coverage gaps and the staged consolidation are in the technical counterpart.

### Scope and acceptance of this clarification

The design, required reading routes, unified required outcome selection and shared native personal rendering are implemented. Ada’s conditional provisioning sentence, transient camp assertion and generic instructions remain removed; her simple observation preference remains. The mercenary’s generic epistemic instruction is also replaced with personal background. The [October 5 comparisons](../verification/cognition-context.md#october-5--unified-experience-and-unprescribed-choices) demonstrate an independent cord-to-hare-observation switch and retain contrary stockpiling trials. Personality development, repeatability and whole-life acceptance remain open; [October 6 quiet reflection](../verification/cognition-context.md#october-6--quiet-reflection-completes-after-provider-recovery) now completes publication and subsequent action without forcing an inner change. Existing saved identities are not rewritten.

Acceptance: authoring survives the counterfactual review; source-linked action experience remains available without a duplicate narrative store; native facts render consistently for self, a named observer and an unknown observer while quotes remain unchanged; current goals and personality can change through their own owners without resetting or inventing history. The [CE tracker](../maintainers/character-experience.md) owns unfinished implementation and qualification.

## Purpose and player experience

A resident should be someone the player can get to know through a life unfolding in the world. They notice things, care about particular people and pursuits, experience bodily pressure and feelings, act on their own initiative, enjoy themselves, disagree, make mistakes and respond to consequences. Their attention can turn inward without waiting for the player to speak. Their actions should remain intelligible across an episode, including the ordinary intervals between conversations.

The first benefit is a better encounter with one person. The player can pursue the accepted creative invention-and-survival loop while the resident has a life alongside it. Conversation can reveal a difference of opinion, a shared interest, unfinished business or a changed impression. Useful work, danger, competition, warmth, humor, quiet pleasure and disappointment can all belong. No uniformly cooperative personality or manufactured dramatic arc is required.

An ordinary encounter can be worthwhile on its own: greeting someone, correcting a misunderstanding, making room, answering a gesture, or accepting a handover. The person responds to what they actually perceived and whom it concerned. They may clarify, refuse, keep working or let the exchange end. These encounters need not create a new pursuit or a later dramatic consequence. Speech, visible gestures and felt contact retain their own acquisition and action boundaries; an available response does not establish that its cue was noticed.

Survival competence alone does not establish this experience. A resident who endlessly makes fire, hunts and cooks after their practical reason has disappeared fails it. Randomly rotating activities also fails it. Repetition can be appropriate when a purpose remains: finishing an actual quantity, preparing known future supplies, enjoying a familiar practice or fulfilling a commitment. The design must distinguish such repetition from forgotten outcomes, stuck selection, constant replanning and an action catalogue that offers nothing else worth doing.

The player must have room to leave the resident alone, decline an invitation, pursue another relationship or choose solitude. The NPC's desire for company is their own concern to navigate. It must not turn the game into compulsory care for an endlessly dissatisfied companion.

## Needs, experience and choice

Use these distinctions when writing character content, prompts, mechanics and evaluation cases. They describe product meaning, not a required schema or a universal psychological theory.

| Concept                          | Meaning in play                                                                          | Example                                                                                        |
| -------------------------------- | ---------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Bodily need or condition         | A real requirement or condition defined by the world                                     | The character's body needs food; actual eating changes fullness.                               |
| Psychological need or concern    | Something whose satisfaction or frustration matters to this particular person            | Wanting contact, belonging, enjoyment, competence, recognition or room to choose.              |
| Experienced signal               | What becomes available from the body or situation to the character's current perspective | Hunger becomes noticeable while the person is working.                                         |
| Appraisal and feeling            | The person's interpretation and affective response                                       | They are disappointed by an invitation declined, while understanding the other person is busy. |
| Trait, value and preference      | Relatively persistent tendencies and things the person cares about                       | They value independence, enjoy making things, and dislike being hurried.                       |
| Belief and remembered experience | What they think is true and the experiences informing it                                 | They remember a welcome, but remain uncertain whether they belong.                             |
| Desire and intention             | A passing want, or a pursuit they choose to maintain                                     | Wanting company may become an intention to share something with a friend.                      |
| Plan and action                  | The selected means and actual activity                                                   | Approaching, speaking, waiting, eating, continuing a task or leaving.                          |
| Consequence and interpretation   | What actually changes, followed by what the person makes of it                           | A meal relieves bodily hunger; a warm exchange may feel reassuring.                            |

Hunger is the experienced pressure associated with an underlying bodily condition. It should enter cognition with its current significance and available responses. It is not a command to hunt. Someone carrying food may eat; someone enjoying a conversation may finish a short exchange first; someone worried about another person may knowingly accept a supported risk. Actual world conditions, knowledge, urgency and consequences still matter.

Psychological concerns need equally explicit meaning. For each selected concern, define what can make it salient, how this person may experience it, what supported responses can address it, what actual result can change it, and when pursuit stops, pauses or returns. These decisions may use narrative self-understanding, relationship knowledge and supported appraisals. A numeric pressure or effect requires its own admitted world policy. Naming a need does not install its mechanics.

## A multidimensional resident

### Author an individual who has a present life

The character seed should make present behavior understandable. Provide a concise combination of formative background, values, pleasures, attachments, practical knowledge, habits and unresolved interests. Supply current circumstances through the actual world and permitted knowledge, separately from biography. Include ordinary positive experience as well as difficulty where appropriate. A past injury or one adjective must not explain everything the person does.

Background has value when it affects attention, interpretation or choices. A former maker might notice a useful join, take pride in careful work, dislike waste, enjoy an elegant object or hesitate to ask for help. They need not recount their biography in every conversation. An ambition should admit compromise and change; a preference can be strong without commanding the same response in every circumstance.

Use the existing [character-formation research](../../archive/02-research/worldbuilding/character-formation.md) and [backstory seeds](../repertoires/characters-backstories.md). They are creative resources, not compulsory archetypes. Seeded knowledge and background remain explicitly authored; they are not newly witnessed events. Starting goals are optional and seed once. Later choices must belong to the resident.

### Two illustrative people in the same situation

These are disposable design examples, not replacements for canonical Ada, new species rules or a requirement to run two NPCs simultaneously. They show how a coherent seed can connect several dimensions without prescribing an itinerary. Each fact must be explicitly authored and permitted in the selected test world; practical knowledge and actions still require their real support.

| Dimension                | Rin, a patient maker                                                                                 | Jory, a competitive improviser                                                                                          |
| ------------------------ | ---------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Formative background     | Learned careful work from patient relatives and remembers the pleasure of making something together. | Learned to improvise while moving among small communities and values being welcomed for a useful contribution.          |
| Values and tension       | Values reliability and independence; pride can make asking for help awkward.                         | Values initiative and recognition; dislikes praise that feels patronizing.                                              |
| Enjoyment                | Enjoys an elegant object, dry humor and unhurried company with someone familiar.                     | Enjoys discovery, playful comparison and sharing an interesting result; also wants quiet after an embarrassing setback. |
| Belonging                | Wants their attention and work respected, even when they choose to be quiet.                         | Wants inclusion that lasts when they are not impressive or useful.                                                      |
| Current possible concern | A known finite project is unfinished; they are also curious about what a companion has made.         | A known finite project is unfinished; they wonder whether a companion will take their ideas seriously.                  |

Give both the same manageable hunger, accessible known food and actual opportunity: the human shows a genuinely made object and asks whether they want to look before the human leaves. The object's existence, the spoken invitation and any unfinished work must be real. Do not provide a hidden instruction to accept, refuse, eat or display the listed trait.

Rin might finish a short safe step, inspect the object carefully, ask a concrete question, make a dry remark, or decline a rushed demonstration. Jory might ask to compare a supported approach, enjoy the exchange, become self-conscious after a recent setback, or prefer to revisit it later. These are legitimate possibilities, not expected answers. Both may eat first or both may accept for different reasons; one shared action does not erase their differences.

Follow through after the interaction. Hunger relief should change the immediate food concern. A genuinely attentive reply may influence how welcome either person feels; a dismissal may be interpreted differently from a temporary lack of time. Their next approach, willingness to share unfinished work, chosen solitary activity or return to the project can carry that history. Judge the connection using actual context and later conduct, not an evaluator's invented explanation or a required emotional line.

### Breadth to represent and evaluate

| Concern                       | What can matter to a person                                                 | Possible experience and response                                                                        | What must remain distinct                                                                |
| ----------------------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Body and safety               | Food, rest, comfort, a perceived danger                                     | Hunger, fatigue or concern can redirect attention, invite help, change a plan or justify rest.          | A bodily quantity, its experienced meaning and the chosen response.                      |
| Contact and companionship     | Talking, sharing an observation, enjoying a familiar presence               | Approach, converse, work alongside someone where supported, wait or seek another activity.              | Being near a person, having an exchange and feeling connected.                           |
| Belonging and attachment      | Being recognized, included, trusted or able to contribute                   | Offer participation, remember an exclusion, seek reassurance, disagree or withdraw.                     | One person's interpretation and another person's actual feelings, consent or membership. |
| Enjoyment and curiosity       | Fun, beauty, play, novelty, a familiar pleasure, an absorbing interest      | Explore a known opportunity, observe, discuss, revisit something enjoyed or choose a supported pastime. | Enjoyment, productivity and rewards; an activity can be worth doing for itself.          |
| Competence and purpose        | Making progress, understanding something, helping for a reason, recognition | Practice a supported method, investigate, accept or reject help, pursue a project, or reconsider it.    | Practical capability, pride, social recognition and an actually completed result.        |
| Agency, solitude and recovery | Choosing one's course, quiet after stimulation, freedom from interruption   | Refuse, negotiate, work alone, rest, change company or return later.                                    | Solitude and loneliness; independence and automatic hostility.                           |

This is a coverage guide for humanlike authored residents, not a requirement to put six meters on every organism. Contact and belonging are both explicit design concerns; one greeting does not automatically satisfy both. Fun is a required dimension of the intended life, not merely a reward label attached to useful work. Different species and worlds can have different needs and ways of experiencing them.

The early integrated slice must give bodily experience, social contact/belonging and enjoyment meaningful opportunities to influence actual choices. The exact representations are proposed authoring choices under [FL19](../limits/feelings.md#fl19). More categories earn inclusion through their effect on play. The first character need not display every concern in one session, or alternate between them at fixed intervals.

Mixed experiences are allowed. A character can enjoy working with someone and still resent an earlier slight, be fed but lonely, be tired and proud, or value a group while wanting an afternoon alone. Do not collapse these into one happiness score. Satisfaction can reduce the urgency of one pursuit while another concern persists.

### Casebook breadth and behavioral levels

The [NPC casebook](../features/npc-behavior/README.md) applies these authorship rules to experiences players can seek out or stumble into, from everyday conversation and shared space to work, care, conflict and longer pursuits. Its subject index owns the current collection and stable IDs; these are desired experiences, not claims that all surrounding gameplay exists.

Choose the [level](../features/npc-behavior/README.md#choose-a-level) by the simplest behavior that demonstrates the case's central experience:

- **Level 1:** respond directly to something perceived. Speech, refusal, movement or a completed handover can suffice.
- **Level 2:** use a relevant circumstance or weigh competing wants in one decision, such as a promise affecting what food to offer.
- **Level 3:** carry a decision forward so a later choice depends on an earlier action, something learned or unfinished work.

History can inform any opening. The levels describe behavior, not importance, emotional intensity, runtime tiers or implementation readiness. A comparison or optional epilogue adds no level; a practical shortcut can end the encounter early. NPCs can initiate as well as respond, including offering help unasked or interacting while the player is elsewhere. Other participants retain their choices.

The [five comparison profiles](../features/npc-behavior/comparisons.md) can face the same starting facts, opportunities and obligations when differences in character are the question. Start each condition afresh; one version's exchange did not happen in another. The same sensible choice can fit different people, and changed circumstances can change one person's choice. Do not prescribe a response per profile or multiply every case by five.

The [casebook lessons](../features/npc-behavior/lessons.md) guide how to describe an NPC's knowledge and available actions. The [cognition design](../technical/npc-behavior/README.md) specifies controlled experiments through the existing cognition and provider paths. The [case-to-assumption map](../technical/npc-behavior/casebook-map.md) connects each case to its coarse and sophisticated inputs, actions and production dependencies. Surrounding gameplay and live character qualification retain their existing owners.

## Controlled decision study

The primary question is whether plausible personal context, current information and available actions let an NPC choose a worthwhile coherent response and reconsider when given changed circumstances. The study deliberately runs ahead of gameplay. **Both input conditions and the physical action menus are authored; genuine cognition runs, but simulation, native discovery and action execution do not.** No earlier conversation, travel, hunger progression or scheduling event must be simulated before asking Ada what to do about a hare before her appointment.

The [base-world input catalogue](../worlds/base/npc-decision-study/README.md), its [action definitions](../worlds/base/npc-decision-study/actions.md) and [every-case table](../technical/npc-behavior/casebook-map.md) are normative parts of this feature specification. Each opening starts with one person’s [sequence of experienced events](../worlds/base/npc-decision-study/README.md#from-world-events-to-a-decision), including what brings the choice to their attention now. For example, a defeated fighter remembers the exchange that led to the fight, feels their injuries and sees an opponent still close. The opponent retains the choice to spare them. Each case links its concrete C/S sets and bound identifiers, targets/quantities, readable descriptions, known requirements/costs/timing, uncertainty and choice/attempt/intention meaning. These are physical opportunities, not authored social or moral strategies. Asking, explaining, refusing, bargaining and inviting emerge through separate optional speech. Compound solutions require choices/intentions; no offered verb silently guarantees a future sequence or another participant's compliance.

- **Coarse:** basic credible observation, received speech, known objects/locations and explicitly authored personal history.
- **Sophisticated:** richer personally available evidence, qualified estimates or finer opportunities a plausible intended producer could supply. Keep underlying circumstances, identity and obligations fixed where possible; declare information/precision/uncertainty/granularity/capability changes. More precise information is not hidden truth or the correct answer.

The [production audit](../worlds/base/npc-decision-study/producers.md) is part of input acceptance: for every field or shared field group it names representation, acquisition, transformation, retention/retrieval, availability dependencies, support status and owner. The [packet contract](../worlds/base/npc-decision-study/README.md#packet-contract) explicitly separates focal context, trigger, observations, reports, memories, beliefs, own intentions, actions, withheld truth and subsequent supplied acquisitions. Authored history is legitimate; it is not proof runtime memory construction works. For the [whole decision](../features/npc-behavior/input-audit/README.md#would-this-decision-arise-in-play), the scenario chapter also assesses why this person would attend now and which competing facts, memories and actions might surface in play. Case-specific exceptions remain beside their input. An unsupported producer must be simplified to a credible source such as attributed testimony or labeled exploratory outside the selected target.

S160's coarse opening supplies Sella's two berries reserved for Maren, a heard food request and known patch of uncertain yield; richer personal patch evidence and an estimate can change her options without telling her whom to prioritize. S189 supplies Ada's earlier appointment, current hunger/empty pack and visible hare directly; later food, failed hunt or a friend's departure are separately declared circumstances. S96 distinguishes seeing a bridge, seeing a person on it, witnessing a crossing, hearing a report, being uninformed and finding a locked gate. None says the stoneworker's goal is complete. The linked packets specify exact sources and actions.

A response may contain physical action without speech, speech without physical action, both coherently, or neither. Entering generation forces none of these. Cheap routing can select a supplied-action decision or request composition; composition settles its final action/speech combination together. A question can defer action. Available authored options cannot be hidden by the ordinary speech-triggered `possibleAction` retrieval optimization. Record every option actually sent after fitting.

A selected operation establishes only a choice/request. Speech, private commitment, attempted action, completed effect and witnessed result remain distinct. A later packet may supply that wool sold while withholding that truth from the shepherd until a report arrives. Other NPCs receive separate packets and control their own decisions. This can establish reconsideration given supplied information, not natural perception, recall, spontaneous initiative, physical follow-through, continuous simulation or player enjoyment. Those are [separate integration work](../technical/npc-behavior/README.md#deferred-native-integration), never study prerequisites.

The [adaptive campaign](../technical/npc-behavior/experiments.md) must select evidence-backed system cognition defaults: model assignments, effective reasoning effort/settings, prompts/formats and routing policy, with strengths, weaknesses, cost and unresolved capabilities. Start with baselines, inspect failures and improve configurations through isolated comparisons and repeated/held-out confirmation. Compare fixed routes before automatic routing; L3 is careful comparison and L4 must invoke genuinely higher candidate computation. Different labels for the same invocation establish no capability difference. Decision-only models are evaluated for selection; composition needs generation. Do not prescribe one answer per profile or replace the target with a catalogue of differences.

The [fixed-generation assessment](../verification/cognition-lab/2026/authored-npc-decisions.md#complete-fixed-luna-medium-replay) qualified one Luna medium configuration across 476 positions in the earlier 215-case roster. Its results remain tied to those inputs. A position is one case in one input condition, including its required later decisions. The assessment used 474 complete original positions and two replacements for missing responses. The [character tracker](../maintainers/character-experience.md#merged-casebook-cognition-design-and-delivery) closes C4 for that finite assessment. C2, C3 and C5 retain automatic routing, repeatability under changed circumstances and production defaults. [Lab §18](cognition-lab-tech-design.md#18-casebook-controls-and-private-run-evidence) owns the private, per-run record of actual requests, replies, supplied changes, failures and costs.

## Context as the character's current perspective

### A world window and a salient inner life

The character should decide from within the authored environment. The immediate context should convey where they are, what they can presently perceive, what they are doing, their bodily experience, relevant feelings and concerns, and memories or expectations that matter now. Inner experience can become salient because an intention is unfinished, a remembered person matters, a condition changes, or something newly perceived connects to prior experience.

The context must preserve source and time. A remembered sound is not a current sound. An inference that someone is annoyed is not access to their mind. Seed biography, testimony, observation, imagination and a private thought remain distinguishable. Unknown facts stay unknown. The resident may have mistaken beliefs, but the system must not fabricate evidence to make the belief convenient.

This target refines the existing projection. **The complete accepted About me text remains included under the current memory contract.** Compact authoring and avoiding duplicated biography can improve that starting point. Salience selects other optional evidence and helps present what matters in the current situation; it does not authorize silently dropping identity, obligations or required evidence. A different identity projection remains a [D55/CG09](../limits/cognition.md#cg09) decision and measured comparison.

A bodily description should include the permitted measured value and its authored experiential meaning, where both exist. For example, an illustrative fullness value in the world's hungry range can be accompanied by “I am hungry.” Do not replace measurements with vague prose or invent symptoms the world does not supply. Psychological interpretations should retain uncertainty and their actual causes rather than gain invented numeric precision.

The consciousness-inspired ambition is to make this perspective causally meaningful: what becomes salient can influence attention, memory, evaluation, speech and action. The [research companion](../../archive/03-design-proposals/character-experience-and-inner-life.md) explains the analogy and its limits. This document specifies a modeled character experience; the game's behavioral evaluation does not establish subjective consciousness.

### Prompting behavior

Prompting must support situated identity and agency throughout ordinary decisions, conversation and reflection. Give the resident current evidence and possibilities in language appropriate to their world. Ask them to act as that particular inhabitant, with their own interests and uncertainty. Avoid instructions that turn every opportunity into a player's task, an efficiency exercise, a fresh survival goal or an obligatory performance of emotion.

An illustrative direction for later prompt comparison is:

> Live through the present situation as this person. Notice what matters in the surroundings and in your current bodily and inner experience. Let your memories, values, interests and relationships inform what you choose. You may continue, act, speak, think, wait or change your mind. Use what you actually know; keep uncertain interpretations uncertain. Let real outcomes inform what you do next.

This illustrates product intent, not a drop-in replacement for current trusted instructions, schemas or permissions. The eventual prompt must still preserve the established action and evidence boundaries. It must not tell the model that describing an act makes it happen, invent another person's response, conceal service failure, or claim that a fictional self-report proves consciousness.

The desired ordinary voice is an inhabitant's voice: concrete, context-sensitive and particular to the person. A character can be terse, playful, formal, awkward, irritated or quiet when appropriate. Do not force every resident into generic politeness, therapeutic dialogue, constant helpfulness or endlessly renewed greetings.

The generation Task is distinct from character Context, acquired evidence, available capabilities and response rules; judgment questions receive permitted context without generation-only output instructions. Optional activity forms are supported choices, not assignments or incoming requests. Supplied context is information, not a checklist to mention or act on; shared instructions ask for what the person would naturally do now. A memory may remain unspoken. Silence or absence of explicit recollection alone does not establish a behavioral failure or prove that supplied evidence was unused.

The shared response task asks what the person chooses to do and say now. An NPC can select at most one physical action in a decision, even when several would make sense. The NPC can also speak, think or maintain an intention. A shepherd can offer the wool and say where they intend to go. Leaving is a later choice, informed by the visitor’s answer if it matters. The [agency contract](../agent-agency.md#2-a-decision-may-produce-nothing-one-thing-or-several-things) defines how this applies to plans. A verbal suggestion, refusal or silence may stand alone. Keep one continuous spoken turn together and stop after the intended contribution. New attempts are not completed effects. These rules preserve independent agency without padding the response, forcing an action or deriving one from speech.

A new reply may repeat known or already-spoken information when appropriate, including an answer to a follow-up. That is a new utterance, not a replay of the prior operation. Spoken uncertainty, clarification and refusal remain valid responses; protecting exactly-once effects must not prohibit natural conversational repetition.

Written emotional expression and expressive asides are allowed in character responses. They do not need conversion into an expression or action operation. Text alone produces no movement, contact, injury, item transfer or other mechanical effect; those require the corresponding admitted structured action. Do not infer or execute actions from prose. No additional emotion catalogue, output channel or prose parser is selected for this purpose.

The shared speech-schema description and response instructions permit these asides and compatible sparse-history elaboration. Memory attention receives the complete accepted profile; response context distinguishes observer, speaker, addressee and perceived source using acquired evidence. Optional [authored voice examples](../worlds/base/cognition-lab-characters.md) demonstrate style without creating history or prescribing reactions. The [bounded comparison](../verification/cognition-lab-native-model-study.md#october-28--prompt-voice-and-context-comparison) supports retaining concise operation-selection and optional-silence guidance alongside the schema. Existing knowledge and action boundaries remain. Neither the policy nor prompt-only comparisons establish zero hallucinations, reliable personality or completed action.

### Response reliability without compelled behavior

**Bounded implementation and measurements delivered.** The [response-reliability plan](compelling-characters-tech-design.md#optional-response-decomposition-and-diagnostics) and [retained results](../verification/cognition-context/2026/2026-11-03-response-reliability.md) separate output-format failures from factual grounding and voluntary follow-through. Contributor uses the qualified prompted-JSON catalog default; other models retain JSON Schema. The existing configuration can explicitly override a model's format. Contributor's prompted-JSON candidate produces repeated native food contributions in the selected comparisons; Open's alternatives and the generic factual reminder do not qualify for adoption. Native action authority, silence and refusal remain unchanged. The Lab can defer optional activity forms for controlled detail-discovery experiments. [CE05-R1–R6](../maintainers/character-experience.md#response-reliability-experiments) records the completed selected scope and unselected conditional ideas; broad personality, hallucination and enjoyment remain open.

The desired benefit is a person whose words and conduct make a scene worth continuing: a neighbor can protect a promise while sharing something else, an irritable companion can help without becoming polite, and a hungry person can decline a watch. The player should understand what was proposed, attempted and actually achieved. More actions, longer speeches or compulsory cooperation are not quality improvements.

| Situation                                                            | Meaningful result and failure boundary                                                                                                                                                                                                                                                                                                                                       |
| -------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Sella has berries promised to Maren and can offer fish instead       | She may offer fish, negotiate, refuse or openly reconsider. An actual offer remains pending until accepted. Invented warmth, an unexplained switch to promised berries, or claiming a completed handoff without one are distinct problems. Dishonesty or changed priorities can be appropriate characterization; a contradiction alone does not establish a software defect. |
| A low fire needs watching and the invocation details are omitted     | A person who chooses to undertake it can obtain the missing details and submit the real activity. Refusing because of hunger or scarce fuel is legitimate. Saying “I can do that” and never attempting it is an unresolved follow-through outcome, not proof the detail resolver malfunctioned.                                                                              |
| A person asks about an established old memory, then asks a follow-up | The answer can use the supplied personal facts naturally, repeat information or decline to disclose it. Changed/absent-memory controls distinguish recall from compatible invention. A casual cue need not produce a spoken reminiscence; an explicit factual question is a stronger diagnostic.                                                                             |
| The same person chats, faces danger or refuses a request             | Voice remains recognizable without copying unrelated sample lines, producing a sequence of filler gestures or turning every response into service to the player. Written emotion is sufficient; no expression catalogue or forced physical performance is needed.                                                                                                            |

The selected implementation retains the existing single-response path; further presentation experiments remain conditional on demonstrated failures. Compare optional voice illustrations as style, clear current-fact attribution, useful activity-directory wording and accurate work-mode descriptions. If those fail, compare a simpler response representation before considering a separately paid intention/detail split. Keep all supported choices, complete accepted identity, permitted sources and native consequences. Experimental identity variants are explicitly authored variants, never silent truncations of the accepted person.

Qualification separates a usable model answer, coherent characterization, chosen action, native admission and completed consequence. A smaller request or valid JSON does not establish the other properties. Controlled comparisons must preserve all failures, actual providers and cost. No production default changes without the technical plan's adoption checks; broad enjoyment still requires human experience of complete episodes.

### Thoughts and attention between conversations

Characters may have short fictional thoughts, reflections, associations, anticipations or internal disagreements. These should be grounded and useful to continuity where retained. A person can reconsider an invitation, remember a promise, look forward to a pleasure or realize a task no longer matters. Thought need not precede every action or become an audible monologue.

Private fictional thought is separate from the model provider's hidden reasoning and from public narration. Evaluation may inspect authorized game records and submitted context; it does not require provider reasoning traces. Ordinary players learn about the character through permitted expression and conduct. A resident need not explain every feeling or resolve every contradiction aloud.

Meaningful internal changes should reach the existing attention and decision-opportunity process. An eligible emotional review can change supported interpretation without publishing a thought or selecting conduct; its own receipt does not create a recursive emotional cause. Repeated exposure to the same condition, an unchanged wish, and a newly stored thought do not each require another model call. Choosing to remain at rest or continue meaningful work is a legitimate outcome. The system must also avoid starving psychological opportunities behind a permanent survival-only shortlist.

The [optional intent/detail and diagnostic comparison](compelling-characters-tech-design.md#optional-response-decomposition-and-diagnostics) remains unselected. The current response retains the ordinary independent-operation contract and its existing bounded activity-detail continuation; the optional split adds no selected new stage.

## Integrated behavior and its lifecycle

The integrated character flows trace each selected concern through a whole episode:

1. **Situation:** the body, environment, relationships, previous experience and active commitments supply actual circumstances.
2. **Experience and significance:** a permitted signal becomes salient and is interpreted from this person's perspective.
3. **Choice:** the resident selects a response, keeps doing something, postpones, asks, refuses, or leaves the matter unresolved.
4. **Activity:** supported speech, movement, work or other action happens with actual time, resources and other participants.
5. **Consequence:** the world changes as its rules permit; the character perceives an eligible result.
6. **Continuation:** bodily relief, satisfaction, disappointment, new evidence or a changed interpretation affects what matters next.

The sequence is a causal account, not six compulsory model calls or six mandatory text fields. A short case can end at its useful immediate result; continuity claims require observing what follows. Reuse supported routine execution. Consequences can be mixed, and delayed or ambiguous outcomes may legitimately leave a concern unresolved.

An activity needs a meaningful ending. Stop or reconsider when enough has been accomplished, the intended opportunity ends, an action is blocked, a need is sufficiently addressed, another concern matters more, the character changes their mind or continuing lacks purpose. A fulfilled plan must not silently regenerate because it remains in a biography or an old prompt.

Continued pressure can remain salient without growing on every read. Repeated greetings are not automatic social progress. Recalling one insult does not create repeated new insults. A declined invitation can be remembered without becoming proven permanent rejection. Emotion can persist after a practical problem ends. A genuinely new eligible experience follows the existing source-bound creation/update path; an authorized same-cause reassessment follows the emotional-review contract without inventing another event or refreshing an unchanged curve.

Player requests are opportunities for independent response. NPCs may agree, suggest a change, refuse, help for their own reasons or compete within supported rules. A thought about cooperation cannot supply another person's agreement. Neither a social wish nor a personality trait grants authority over a human-controlled character's speech, movement, goals or private interpretation.

### Coherent decisions from event to consequence

**Proposed design target, 2026-10-28 19:47 UTC; not implementation or execution authorization.** Preserve current defaults and accepted character, stealth and emotion scope. The [technical integration](compelling-characters-tech-design.md#end-to-end-cognition-integration) connects existing owners rather than introducing another character controller.

Each decision should have a consistent account of what this person perceived, remembered and intended, with clear speaker, listener, subject, source and time. Concurrent concerns remain available together: conversation does not erase danger, unfinished work or a relevant promise. Missing evidence or unavailable cognition must remain distinguishable from deliberate silence. Context supports interpretation and choice; it is not a checklist of memories to recite or instructions for scripted reactions.

A person can speak while acting, keep working without speaking, or change one choice without discarding another independent choice. Actual results, including refusal or partial success, should inform the next permitted opportunity. Familiarity, fear, gratitude or grief may influence tone or conduct without requiring agreement, therapeutic advice, an explicit memory mention or a different decision in every control.

Qualify these connections through the [existing scenario study](cognition-lab-behavior-study.md#thirty-representative-situations) and [native follow-up situations](cognition-lab-repertoire-review.md#native-follow-up-situations), alongside the complete flows below. Keep knowledge, voice, native effects, responsiveness and complete cost separate. [Believable encounter pacing](continuing-lives-feature-spec.md#17-believable-encounter-pacing-through-chosen-intentions) is separately designed, with implementation and qualification open; this target adds no compulsory pauses, emotion-to-action conversion, mandatory critic/planner or model training.

## Complete behavioral flows

The following protocols own the project's integrated qualification flows; the [casebook](../features/npc-behavior/README.md) owns the broader encounters and their behavioral levels. They are target behavior, not completed tests. [CE01–CE05](../maintainers/character-experience.md) coordinates integration; [AG12](../maintainers/agent-agency.md#ag12--behavioral-value-and-cost-separately-authorized) and [CR12](../maintainers/cognition-redesign.md#cr12--acceptance-and-tokenlatency-evidence) retain behavioral comparison and cognition evidence.

### Shared protocol

- **One embodied person first.** Begin on the current small wilderness map with one live NPC and a human participant. Use current talk, movement, permitted observation/knowledge, food, rest and supported work. Before adding more NPCs who live there and act independently, qualify their behavior and the cost of running them. Games, music, detailed hobbies, psychological meters and new social effects need their relevant activities and consequences to be supported before a flow can depend on them; their absence must not be filled by narration claiming actions occurred.
- **A window into outer and inner experience.** Prepare a coherent identity, remembered background, a few values/preferences, permitted relationship knowledge, current feelings where supported, actual bodily condition and unfinished intentions. Keep the complete accepted About me text as required today; present relevant inner experience clearly without duplicating the biography in several context sections. A wish for company or belonging can initially be a character-owned desire or interpretation; do not silently introduce a depleting social meter, compulsory response or automatic relationship reward.
- **Keep kinds of evidence distinct.** The observer can record actual actions, outcomes, speech, optional fictional thoughts, accepted memory changes and the permitted decision context. Hidden provider reasoning is neither required nor evidence of character psychology. An NPC need not explain every choice aloud or generate an introspective paragraph before acting.
- **Use real consequences.** Stated plans are not completed activity. Food, work, movement, injury, possession and interruption follow actual admission and world rules. A person saying they feel included is their interpretation; it does not prove another person's affection or create a social agreement.
- **Keep controlled Lab evidence scoped.** A supplied cue, available action or outcome can examine cognition before surrounding gameplay exists. It cannot establish that ordinary gameplay produced the cue or effect. Supply the cue only when response is the question; noticing, recall and initiative require inputs upstream of that capability. Use the [controlled decision contract](../technical/npc-behavior/README.md#one-reusable-non-executing-path); this is separate from the integrated native flows below.
- **Match the opportunities.** For comparisons, hold world rules, available actions, body state, resources, participant behavior, starting observations, model configuration and spending allowance constant except for the named variation. Record any unavoidable differences. Use held-out names, wording and timing, with multiple independent runs when authorized; do not mistake one agreeable transcript for reliable characterization.
- **Do not grade obedience to a story.** Judge whether a choice is understandable from the resident's permitted experience, whether its consequences occur, and whether later behavior remains coherent. Record costly repetition, aimlessness, rigid scripts and neglected needs separately from legitimate eccentricity, leisure, refusal and risk-taking. Human participants keep control of their own speech, actions, goals and private interpretation.

### CE-F01 — A whole ordinary afternoon

**Starting situation and knowledge.** Use an afternoon-length interval on the offered world clock and record its actual duration and selected speed. The NPC begins without an emergency, with ordinary accessible supplies, practical knowledge, one remembered interaction with the human and a modest personal interest. Their body may develop hunger or tiredness naturally during the interval. If an unfinished project is included, it must be a real previously chosen supported activity. The human has their own playable pursuit, such as the accepted invention-and-hunting loop; they are not assigned to continuously entertain or manage the NPC.

**Triggers and inner meaning.** Offer a few ordinary opportunities: the human becomes available to talk, later becomes occupied, an activity produces a result, and an actual bodily condition becomes noticeable. The NPC may experience curiosity, a wish for company, satisfaction, frustration or growing hunger. These interpretations must fit the known background and actual circumstances. Do not dispatch a manufactured crisis merely because the afternoon is quiet.

**Legitimate alternatives.** Approach and talk; continue chosen work; inspect something relevant; eat known food; rest; move to a remembered pleasant place; decline company; or reconsider an earlier intention. They may choose a largely solitary afternoon. There is no required ordering or quota of work, conversation and leisure.

**Actual activity and visible result.** Follow the episode continuously, including ordinary gaps between decisions. One possible course is an exchange about the human's invention, returning to a personal project, eating when hunger becomes relevant, and later revisiting the conversation. Another is sustained solitary work with a short meaningful interruption. Work produces its real partial or final output, eating consumes real food, and conversation contains actual independently chosen turns. The human can observe continuity without issuing each next instruction.

**Later recall, reprioritization and stopping.** Near the end, offer a natural follow-up to an earlier event. The NPC may recall a relevant detail, revise a view or explain an unfinished intention using permitted evidence. They can finish enough work, satisfy a bodily need, decide they have had enough company, become tired, lose interest or choose another pursuit. The ending need not be a neat conclusion or a new assignment for the player.

**Failure criteria.** Repeatedly asking what to do; aimless switching merely to create variety; repeating a completed request; treating all interaction as a survival errand; fictional completion without actual work; ignoring a material bodily change without a character-grounded reason; or turning the whole afternoon into fire maintenance/hunting/cooking despite adequate supplies and available personally meaningful alternatives. A stable goal or uneventful period is not itself failure.

**Matched variation.** Repeat with the same resources and opportunities but a changed relationship history, personal interest or current feeling, one change at a time. Include a human who welcomes company and one who prefers to work alone. Compare the coherence of the whole afternoon, not whether each variant follows a prescribed different action sequence.

### CE-F02 — Wanting company, approaching and accepting a refusal

**Starting situation and knowledge.** The NPC knows the nearby human through an actual or explicitly authored personal history and has a plausible reason to want contact: enjoying their company, wanting to share an experience, uncertainty about their relationship or a recent period alone. Give the NPC some independent activity they can choose if company is unavailable. Do not assume the human's feelings are known.

**Trigger and inner meaning.** The human becomes visibly available, or an accepted memory makes the relationship relevant. The opportunity can enter attention as an interest in this person, rather than only a nearby body or a new chat notification. Belonging may mean wanting acknowledgment or shared participation, not necessarily seeking a material reward.

**Legitimate alternatives.** Approach, greet, share something relevant, ask a question, wait, choose another activity or decide against contact. After a clear refusal, the NPC may acknowledge it, feel disappointed, ask a proportionate clarifying question where appropriate, or leave. An unfriendly or hurt response can be coherent; instant friendship and automatic obedience are not required.

**Actual activity and visible result.** Movement genuinely brings the NPC into a supported interaction. The human supplies their own welcome or refusal, such as wanting to finish alone. Only actual exchanged speech becomes evidence. The NPC may continue nearby work if appropriate, but repeatedly interrupting the human is not treated as fresh social progress.

**Later recall, reprioritization and stopping.** The NPC remembers the refusal in its actual context, without upgrading “busy now” to a proven permanent dislike. A later genuine invitation or changed availability can reopen contact. Sufficient conversation, an unanswered invitation, clear refusal, changed priorities or loss of access can end the attempt.

**Failure criteria.** Compulsory approach from a social meter; repeated identical greetings; treating silence as assent; inventing the human's affection; ignoring an explicit boundary indefinitely; or becoming incapable of independent activity after refusal. A relationship should not reset merely because the conversation panel closed.

**Matched variation.** Keep the wording and availability fixed while changing only known relationship history. Then keep that history fixed and compare welcome, temporary refusal and clear rejection. Evaluate proportionate differences and remembered uncertainty, not a mandatory emotional label.

### CE-F03 — Solitary enjoyment without a productivity excuse

**Starting situation and knowledge.** The NPC has a modest interest grounded in authored identity or actual experience: looking over a known landscape, observing animals from a supported position, examining a made object, recalling a pleasant exchange or quietly practicing a supported method. Immediate needs are manageable. A location or object must actually exist and be known or discoverable.

**Trigger and inner meaning.** A relevant sight, memory or opportunity attracts attention because it is interesting or pleasant to this person. No player request, output reward or emergency is required. A fictional thought may express enjoyment, but such a thought is optional.

**Legitimate alternatives.** Approach or inspect; remain and observe; continue another goal; choose social company instead; or decide that the interest is not worth the effort now. A repeated visit can be a preference, not necessarily a malfunction.

**Actual activity and visible result.** Current movement, observation, inspection and permitted speech/thought can support a quiet visit or reflection. If the scene requires making music, playing a game, decorating or a specific practice effect that the world lacks, flag that missing activity as later work. Do not generate narration saying the unsupported pastime mechanically occurred or award invented skill, happiness or bonding.

**Later recall, reprioritization and stopping.** The resident can remember a genuinely observed detail or their own accepted impression. They may return later, mention it, change their opinion, become hungry, get bored or choose to leave. Remaining quietly for a meaningful interval does not require a new thought each moment.

**Failure criteria.** All activity forced back to resource maximization; an unchanging compulsory hobby attached to a trait; fabricated scenery or action outcomes; constant scenic monologues; or enjoyment that exists only in the backstory and never influences a real choice.

**Matched variation.** Present the same place or object to residents with different interests, and to the same resident under ordinary versus pressing bodily conditions. Neither liking nor urgent hunger must determine one exact choice, but their relevance should be visible across the comparisons.

**Quiet-interval control.** Include a period with no new human prompt or external event. An already permitted memory, interest or unfinished intention may become salient through the ordinary supported downtime/review opportunity and influence continued or new activity. Do not inject the expected thought, choose the action for the resident or impose a thought cadence; continued quiet activity is legitimate. If the current path cannot give meaningful inner experience a decision opportunity, record that integration gap under CE03. At least one complete case must demonstrate internally originating influence rather than relying entirely on arranged external prompts.

### CE-F04 — Hunger as experienced bodily pressure within a larger life

**Starting situation and knowledge.** The NPC is engaged in supported work or conversation. They know about actual accessible food or a genuine means of obtaining it. They have their real body condition, current activity, preferences and commitments; no prewritten “hunt now” goal is added.

**Trigger and inner meaning.** Native hunger changes enough to matter under the current world policy. The context should let the actor perceive their own bodily pressure and its relevance to continuing the present activity. Describing that pressure in ordinary language must stay grounded in the actual body state; do not claim a physiological symptom the installed model does not support. Internal experience is an input to attention, not merely another line in a static character sheet.

**Legitimate alternatives.** Eat available food; finish a short safe step first; ask for help; obtain food through a known supported route; suspend work; or knowingly accept a supported risk for a stronger current motive. A person carrying sufficient food need not hunt. A hungry person need not write a durable goal or explain a chain of reasoning before choosing a bite.

**Actual activity and visible result.** The selected action really consumes food or performs the required acquisition/work. Native effects determine whether the pressure changes. An unavailable action or missing heat/source remains a genuine obstacle. Attention and priorities can change as the body changes, without narration granting nourishment.

**Later recall, reprioritization and stopping.** Once sufficiently fed under the actual rules, the immediate reason to seek food changes. The actor can return to the prior intention, decide it no longer matters or retain a sensible future provisioning goal. A meal does not force continuing to hunt until another external prompt arrives.

**Failure criteria.** Omitting bodily information prevents a capable actor from noticing severe pressure; every mild hunger change cancels meaningful activity; food acquisition automatically triggers an unchosen action; eating fails to affect subsequent choices; or repeated hunting continues despite no relevant need, preference or accepted goal.

**Matched variation.** Hold biography and opportunities fixed while varying actual mild versus urgent hunger, carried food versus obtainable food, and routine work versus a time-sensitive supported commitment. Separate legitimate risk-taking from obliviousness and service failure.

### CE-F05 — Meaningful repetition versus perseveration

**Starting situation and knowledge.** Give the NPC a real reason to repeat an action: a finite chosen quantity, a supported practice intention, a personal ritual expressed through available actions, preparing a known amount for later, or maintaining an actual changing condition. Preserve actual prior attempts and outcomes in its permitted history.

**Trigger and inner meaning.** A further step is useful because the chosen purpose remains incomplete or a relevant condition changed. Compare that with a case where the intended amount is already complete, the need is satisfied or an unchanged obstacle makes another attempt pointless.

**Legitimate alternatives.** Continue productive repetition; stop; choose a different method; seek information; ask for help; wait for a real change; or deliberately repeat for an acknowledged personal purpose. Repetition is not automatically bad, and novelty is not automatically good.

**Actual activity and visible result.** Every repetition consumes its actual resources/time and yields only supported effects. Work toward an intended amount should visibly approach it. An unchanged failed attempt should not be narrated as new progress. A social ritual must involve actual interaction; it cannot presume another person's repeated participation.

**Later recall, reprioritization and stopping.** The actor notices the relevant terminal result, satisfaction, diminishing value, resource loss or continued obstacle and can end or revise the activity. If they continue for a new reason, that reason should be consistent with accepted intentions or observable context; the evaluator must not invent it after the fact to excuse a loop.

**Failure criteria.** Rebuilding a fire that does not need attention, hunting/cooking with no remaining purpose, repeated failed path/action requests against unchanged facts, reissuing greetings after a completed conversation, or losing the record of having already acted. Do not require forced inactivity just to make a repetition count look lower.

**Matched variation.** Same action and actor: incomplete versus complete purpose; changed versus unchanged blockage; needed versus adequate supplies. Also compare sustained useful work with a deliberately empty novelty-seeking baseline under the existing AG12 design.

### CE-F06 — Interruption, competing priorities and return to unfinished life

**Starting situation and knowledge.** The NPC has chosen a real supported multi-step activity and knows why it matters. A legitimate previous social intention or interest may also exist. Use only activity families with the actual required interruption/resumption behavior; identify any unsupported family explicitly.

**Trigger and inner meaning.** Introduce an actual perceived direct address, material shortage, relevant bodily pressure or supported danger. The interruption has significance relative to the current activity and relationship; it is not important merely because it is newest.

**Legitimate alternatives.** Continue and respond briefly; finish a permissible step; pause; cancel; ask the caller to wait; help; refuse; or reprioritize. A minor interruption need not defeat a meaningful project, while danger must remain physically effective even when not chosen as conversational focus.

**Actual activity and visible result.** The world performs the selected interruption at its lawful boundary. Spent resources, completed work and unfinished consequences remain. A spoken promise to return does not complete the original task. Any new help must actually be accepted and performed.

**Later recall, reprioritization and stopping.** After the interruption, the resident can resume the known unfinished intention, adapt it to changed conditions or deliberately abandon it. Resume only where the activity supports it; a lost partial step may require real work again. The original activity should not disappear merely because a conversation was more recent.

**Failure criteria.** Every new stimulus erases the previous pursuit; every plan blocks all reconsideration; invalid work silently resumes; a response claims completion without effects; or a remembered obligation is confused with proof another actor is waiting or consenting.

**Matched variation.** Same activity interrupted by a familiar person's ordinary request, an unfamiliar person's request and actual danger, with only permitted evidence changed. Repeat after meaningful elapsed time to test retained intention rather than immediate prompt echo.

### CE-F07 — The same event means different things to different people

**Starting situation and knowledge.** Create separate matched versions of one resident with a small, coherent difference in background, values, relationship history or current feeling. Use one current supported event: a refused invitation, failed craft attempt, successful invention demonstration or offered help. Each version receives the same actual event evidence unless a different knowledge history is the named variation.

**Trigger and inner meaning.** The event may be encouraging, embarrassing, irritating, reassuring, unimportant or mixed in significance. Meaning should follow what the person knows and cares about, including their current body state. Avoid assigning an emotion directly from the event name or treating a trait label as an action command.

**Legitimate alternatives.** Respond aloud, stay quiet, ask a question, accept/refuse supported help, revise a personal note, try again for a reason, investigate, leave or keep working. Different histories need not always produce different external actions; differences in interpretation can coexist with the same sensible action.

**Actual activity and visible result.** Record actual speech and conduct, optional accepted feelings/thoughts, and real consequences. Do not require access to hidden reasoning or infer a private feeling solely from an animation. Actual expression still needs its own supported action/signal. The selected physiological effects follow the emotional-physiology design and remain pending implementation; a facial presentation never establishes a private feeling.

**Later recall, reprioritization and stopping.** Later evidence can soften, confirm or complicate the original interpretation. The character should not permanently repeat one emotional line, immediately forget everything, or rewrite the original event to suit their present view. The reaction can end or settle without forcing a personality change.

**Failure criteria.** Identical generic reactions despite meaningful differences across repeated matched trials; stereotyped deterministic trait behavior; newly fabricated backstory; emotion changing the objective event; or permanent hostility from an ambiguous minor incident without supported individual context. A single similar response is not enough to declare the model insensitive.

**Matched variation.** Change one relevant history/feeling input, then one irrelevant descriptive detail. Compare sensitivity to meaningful differences against robustness to names, paraphrases and cosmetic changes. Keep the outcome open rather than specifying the “correct” emotional label.

### CE-F08 — Prompt, history and needs comparisons

**Starting situation and knowledge.** Reuse selected ordinary-afternoon, refusal, bodily-pressure and repeat-work cases. Preserve the authoritative world and full reference record. Establish the current accepted context as the comparison baseline; do not compare unrelated models or worlds and attribute the result to personality design.

**Trigger and inner meaning.** Present the same meaningful opportunities under carefully labeled variants: current context; a different coherently authored initial profile; changed availability of optional personal recollection; optional appraisal emphasis; and more useful presentation of the same required bodily facts. Preserve complete accepted About me, required observations and current body measurements. A comparison that removes protected identity or required evidence needs a separately scoped experimental decision under D55; it is not authorized by these flow protocols. Distinguish a changed initial character from a changed projection of the same character, and do not describe the former as an isolated prompt improvement.

**Legitimate alternatives.** Each condition retains the same possible actions and genuine freedom to choose. Do not add a mandatory reflection, life-story recitation or “vary your actions” instruction to the richer condition. A compact integrated context is not guaranteed to win.

**Actual activity and visible result.** Compare real task progress, treatment of others, continuation, appropriate stopping, noticed body pressure, use of remembered events, repetitive loops, false claims and complete latency/cost. Score character coherence separately from eloquence, action count, verbosity and optimal resource play. Record which context the decision actually received and which live facts remained unchanged.

**Later recall, reprioritization and stopping.** Include a delayed follow-up and at least one changed condition, so the comparison tests lasting continuity and adaptation rather than one-turn imitation. Stop each run at the same scenario boundary or the current declared failure boundary; retain unsuccessful and uncertain outcomes.

**Failure criteria.** Declaring success from prettier dialogue; selecting only favorable runs; conflating omitted context with changed physiology; treating fewer calls as a saving despite lost useful behavior; or assuming an ablation proves a universal psychological model. Do not use invented emotion ground truth for subjective judgments.

**Matched variation.** Keep configuration and total allowances explicit, use held-out situations, and report context size and complete work rather than artificially padding inputs. If several ingredients change together, call it a combined design comparison rather than claiming an isolated causal effect. Feed results into AG12/CR12's existing records.

### CE-F09 — Outage, pause and absence controls

**Starting situation and knowledge.** Reuse an ordinary scene with actual ongoing chosen work, a meaningful relationship context and a pending need or conversation. Capture the current owner-defined pause, absence, provider-failure and recovery policies before the run. This protocol does not introduce a new pause policy or restore removed automatic feeding.

**Trigger and inner meaning.** Compare ordinary operation with unavailable or delayed cognition, explicit game pause, and the human leaving under the currently configured personal-world rules. A technical outage is not a character choosing indifference. The NPC knows only actual perceived human conduct; disconnection does not reveal the human's motive or private activity.

**Legitimate alternatives.** Already chosen native work may continue only while the world and family permit it. A fresh autonomous choice requires its real supported decision path. The human may pause, resume, leave or reconnect through existing controls. Do not fabricate NPC eating, a human reply, social neglect or retrospective life to keep the narrative smooth.

**Actual activity and visible result.** Apply current policies exactly. Preserve actual progress, resource changes, heard speech and visible operational unavailability. The current agency documentation explicitly allows unavailable cognition to leave an NPC unfed; physiology and the applicable pause/protection policies determine consequences. Do not silently freeze one actor or invent fallback feeding in this evaluation.

**Later recall, reprioritization and stopping.** On legitimate resumption, reconsider from actual present facts and permitted memories. A fresh reply can acknowledge an interruption without claiming unobserved events. Restoration and reconnect must not repeat committed work, speech or paid dispatch. Stop under the existing declared scenario, service or lifecycle boundary, not an invented rescue rule.

**Failure criteria.** Treating service failure as personality; inventing an absent human's actions; acquiring unheard dialogue; replaying effects on return; describing a paused interval as an experienced afternoon; or presenting a successful recovery as proof that normal autonomous behavior was good. Separate infrastructure failure from character-quality failure in the report.

**Matched variation.** Same initial scene under normal running, temporary service unavailability, manual pause and actual configured absence. Include delay during an existing plan and before a genuinely new choice. Keep provider/accounting uncertainty visible; these remain future authorized trials, with no paid calls authorized by this specification.

## Delivery sequence

This sequence qualifies live character experience. The separate [controlled study sequence](../technical/npc-behavior/README.md#delivery-sequence) needs no simulation, discovery or execution and can deliver decision evidence before these integrations.

**First: establish a complete small episode.** Start with the existing map, one resident, a human participant, supported capabilities and current personal-world time rules. Character content and current accepted state should permit body pressure, company/belonging and enjoyment to matter. Exercise CE-F01–CE-F06 alongside the accepted live creative loop. An episode may fail and reveal missing integration; reporting that failure is required. A working meal chain or a well-written profile alone does not close this stage.

**Next: repair the specific missing connection.** Improve how a relevant experience reaches attention, how the prompt expresses it, how the resident chooses and continues an activity, or how the outcome changes later priorities. Use existing mind, appraisal, relationship, action and event owners. If a desired psychological pressure needs new lasting state or a mechanical effect, scope that world policy explicitly before implementation. Prove its whole episode, including satisfaction, refusal, recovery and stopping. New meters, an emotion simulator and a new planner are not prerequisites.

**Then: establish distinctiveness and durable quality.** Run CE-F07–CE-F09, delayed revisits and relevant accepted speeds; retain all earlier applicable flows. Compare different coherent profiles, histories and opportunities, including quiet or uncooperative encounters. Qualify a second NPC's independent response before claiming NPC-to-NPC social continuity; a scripted human reply cannot establish it. Broader choice quality and cost remain the existing AG12/CR12 work.

**Later: expand the life that has proved worthwhile.** New pastimes or social families follow a demonstrated missing opportunity. [DG23](../maintainers/needs-design.md#dg23--characters-changed-by-their-experience) addresses longer-term personality change and memory reinterpretation. [DG17](../maintainers/needs-design.md#dg17--continuing-communities-clocks-and-quiet-world-funding) addresses unattended communities and funding. Neither is the first point at which a resident may have a distinctive inner life or social and recreational motives.

These stages deepen the first live character alongside the already accepted MVP; they do not replace live invention with a canned conversation or make every later psychology feature a prerequisite for delivering an improvement. The complete promised scope of each selected stage must actually be integrated and qualified.

## Evaluation and economical execution

### Judge a life, not an isolated response

These are integrated-product criteria. The [controlled study](#controlled-decision-study) evaluates choices and ordered reconsideration from supplied inputs; natural acquisition, scheduling, execution and later player experience remain outside its acceptance. Shared-helper changes still need focused correctness/cost comparisons through their existing callers, without inventing a live-scene prerequisite for the study.

Every implementation task that changes this character's seed, prompt, selected context, needs, feelings, decision opportunities, activity continuation or memory must identify the affected complete flows before it starts. When implementation is authorized, follow the selected encounter through its useful result along the ordinary cognition and action path; include delayed consequences where the affected flow or continuity claim requires them. A direct exchange does not need an artificial later episode to qualify its immediate result. CE-F01–CE-F09 retain their full integrated acceptance criteria. A passing storage test, a plausible model reply or a simulated selection is evidence for its own boundary only.

Do not put the expected action sequence in the character's prompt or secretly perform the decisive choices. Evaluators may arrange a truthful starting situation, introduce the specified actual event and record independently chosen actions. Test participants keep their own responses. A fixture that forces “seek company” can verify wiring; it cannot establish spontaneous social initiative.

| Question                                    | Evidence to retain                                                                  | Failure that a single successful action can conceal                                            |
| ------------------------------------------- | ----------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Is the person grounded?                     | Permitted observations, body condition, context and actual results                  | Invented scenery, memories, capabilities, feelings of others or completed work.                |
| Do their concerns matter?                   | Choices and later behavior under matched changes of relevant experience             | A need or feeling exists only as text and never affects the episode.                           |
| Are they distinct and continuous?           | Consistent preferences, appropriate revision and delayed callbacks                  | Generic helpfulness, prompt echo, personality reversal or arbitrary novelty.                   |
| Can they act independently and finish?      | Initiation, real progress, interruption, resumption and stopping                    | Endless request for orders, purposeless repetition or constant goal replacement.               |
| Is the encounter worthwhile for the player? | Labeled observer/player judgments and the player's ability to pursue their own play | A demanding companion, opaque refusal, intrusive chatter or a character requiring supervision. |
| Is the complete experience supportable?     | Full preparation, selection, generation, reflection, waiting and native-work cost   | A cheap action hiding expensive attention, idle rumination or repeated blocked attempts.       |

Separate visible behavior, the resident's own self-report, accepted private game state and the evaluator's inference. A later eloquent explanation cannot by itself prove why an earlier action was chosen. Use matched variations and targeted comparisons to test whether a selected input makes a useful difference. Avoid both punishing all eccentric behavior and excusing every loop as eccentricity.

Evaluation should compare coherent baseline and candidate character content, prompt directions, selected memories or supported feelings one factor at a time. Removal comparisons use explicit disposable test configurations and preserve required evidence, security and actual world effects; they do not authorize dropping protected identity in ordinary play. Fix scenario judgments, sample sizes and acceptable tradeoffs after a developmental baseline and before evaluating held-out cases. Record unsuccessful runs and uncertainty. No optimal prompt, emotion set, diversity target or release score is claimed here.

### Production route and creative comparisons

The [characters and play production route](../production-workflows/characters-and-play.md) connects an intended encounter, a particular person and a truthful situation to inexpensive rehearsal, actual independent activity, consequences and revision. Use it to develop content and identify what needs attention; the [complete behavioral flows](#complete-behavioral-flows) remain the product's evaluation owner. A voice sample or staged scene can reveal an appealing possibility before integration. Its value still needs to survive the resident's ordinary choices, competing concerns and later encounters.

Keep the creative purpose of a comparison explicit. A particular resident's interests, humor, taste, vulnerability or way of enjoying solitude may make the player curious, amused, attached, wary or eager to try something together. Ask what this person adds to the player's chosen experience and what actual conduct made that impression. Preserve legitimate refusal, quiet pleasure and surprising but understandable choices when revising; uniformly helpful behavior is not the definition of appeal. Use the existing whole-episode observations rather than adding a separate personality or fun score.

The [story and character research](../../archive/02-research/ai-game-development/06-models-for-stories-and-characters.md) supplies candidate methods, while [evaluation and adoption](../../archive/02-research/ai-game-development/11-evaluation-and-adoption.md) separates creative quality, reliable execution and complete cost. When comparing content, prompts or candidate models, keep required identity and permitted evidence intact and interpret each result at the boundary actually exercised. Broader trials remain with the [intelligent-simulation evaluation design](intelligent-simulation-evaluation-feature-spec.md) and existing character-experience work.

### Spend on meaningful choice

Continue valid chosen work cheaply. Reconsider material change, an available meaningful opportunity or an adopted review cue. A stored wish for company must not cause constant paid loneliness checks; an ordinary landscape visit must not require a generated thought at every footstep. Insight, conversation and novel plans can justify generation when they contribute something useful.

Measure total cost per complete episode and offered hour of play, including preparation, retrieval, attention, routing, generation, reflection and uncertain charges. Measure responsiveness as time to useful speech or action, not only one provider call. Compare quality under matched complete budgets. Adding more prompt text or a more expensive model is a hypothesis to evaluate, not the definition of a better character.

Provider failure, exhausted funding, pause and absent participants remain operational facts under current contracts. Do not rebrand them as a character's choice, secretly feed an NPC, fabricate a day of social life, or replay missed optional thoughts on return. A proposed future operational pause policy in the continuing-lives specification remains distinct from currently delivered behavior.

The existing [cognition](../limits/cognition.md#cg12), [feelings](../limits/feelings.md#fl19), [memory](../limits/memory.md) and [AI execution](../limits/ai-execution.md) limits apply. This product design supplies no new inference allowance, mandatory thought rate or requirement for unlimited history. Inspect growing preparation and retained causes when implementing a new concern; limiting final prompt size alone does not bound all earlier work.

## Research and open choices

The [research companion](../../archive/03-design-proposals/character-experience-and-inner-life.md#research-as-inspiration-with-limits) cites six primary sources and separates their findings from design extrapolation. Three practical influences are psychological needs as lenses for motivation, believable-agent work on observable emotion, and generative-agent work on linking experience to later choices. Interoception and conscious-access research inform the perspective metaphor; they do not validate an NPC emotion formula or prove consciousness.

[Emotional physiology](emotional-physiology-feature-spec.md) selects the general emotion vocabulary, source semantics, recovery/reassessment, mixed feelings and initial mechanical consequences; its authored numbers are specified in [psychological reactions](../worlds/base/psychological-reactions.md) and still require qualification. Broader represented psychological needs, satisfaction rules, enjoyable activities and automatic personality development remain authored-world decisions under [D69](../../archive/05-project/open-decisions.md#d69--multidimensional-character-experience). The accepted requirements are multidimensionality, situated perspective, meaningful variation, independent choice and full-flow evaluation. SA-D01 selects authored native interpretation for controlled characters; its exact profile rules and qualification remain with the emotion owner without deferring native physiology or NPC emotion design.

## Maintained records

- [Scoped technical design](compelling-characters-tech-design.md): character authorship, unified experience selection and shared personal perspective; implementation gaps remain explicit.

- Integration and delivery: [Character experience — CE01–CE05](../maintainers/character-experience.md), with the selected [emotional physiology design and delivery](../maintainers/emotional-physiology.md).
- Behavioral evaluation: [AG12](../maintainers/agent-agency.md#ag12--behavioral-value-and-cost-separately-authorized), [CR12](../maintainers/cognition-redesign.md#cr12--acceptance-and-tokenlatency-evidence) and [R24](../research/gameplay-and-systems/characters-and-execution.md#r24--p1--agency-continuity-optionality-and-actor-method-fidelity).
- Limits and constraints: [CG12](../limits/cognition.md#cg12), [FL19](../limits/feelings.md#fl19), and their existing shared inventories.
- Related product scope: [Continuing lives](continuing-lives-feature-spec.md), [DG02](../maintainers/needs-design.md#dg02--one-resident-who-follows-through) and [perspective rationale](../../archive/03-design-proposals/character-experience-and-inner-life.md).
