# Perception and attention — behavior

This document specifies the desired common behavior. [Authoring](authoring.md) defines the supported ways to express it; the [scenario collection](scenarios-and-acceptance.md) defines concrete acceptance cases. Numerical settings are owned by the [base-world profile](../../worlds/base/perception-and-attention.md), not by the engine.

## 1. Purpose and scope

Characters should notice consequential changes, maintain useful activities, and offer believable opportunities for distraction, stealth, rescue, cooperation and discovery. A person can notice an arrival without continuously following the visitor. The same person can later notice the visitor taking a dangerous action because that is new evidence with a new consequence.

The feature covers personally received changes, interests and active commitments; sensory salience and selective acquisition; admission and ranking of closer observation; evidence for ordinary cognition; combinations of cues; continuing conditions; and honest continuation and recollection. It supports autonomous people, native creatures or machines, and directly controlled characters through their actual capabilities.

The feature does not implement new senses, combustion, theft law, morality, combat, crafting loss, personality or model inference. It consumes supported evidence and actions from those owners. It does not require every NPC to think about every event or every world to have human sight, hearing, jobs or autobiographical memory.

## 2. Terms, inputs and outputs

| Term                 | Meaning                                                                                                                                                                                                                                        |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Occurrence           | Something that actually happens, such as an impact, utterance or state transition. Its hidden causes are not automatically known.                                                                                                              |
| Received observation | The facts a particular character acquires through an available sense, bodily channel or permitted communication, with actual time, source association and uncertainty.                                                                         |
| Candidate            | One proposed observation demand, which may concern a person, object, part, workpiece, occurrence, direction, region or received group. One observation can support zero, one or several demands; an entity identity is not required.           |
| Concern              | An actual reason this character cares: their bodily safety, accepted work, chosen watch, known responsibility, expressed interest, expected reply or useful opportunity. A biography sentence alone is not a continuously monitored condition. |
| Attention reason     | A supported relationship between a candidate and a concern or striking cue, with priority, requested observation, evidence and an ending rule.                                                                                                 |
| Brief demand         | A finite need to register or check a cue. Serving it does not imply sustained tracking.                                                                                                                                                        |
| Continuing demand    | A need to maintain useful current detail while a supported situation or accepted commitment remains applicable.                                                                                                                                |
| Sensory salience     | How strongly a physically available signal stands out for this sense at this location: received contrast, abrupt change and distinguishable signal features. Personal importance and habituation are separate.                                 |
| Interpretation       | The character's potentially mistaken account of what observations mean. It remains distinct from a directly received fact.                                                                                                                     |

### Inputs

The feature may use only:

- Personally received facts, their original occurrence and acquisition times, supported location/bearing, independently supported source associations, observed participants, uncertainty, and known changes or continuity.
- The observer's current capabilities and actual physical coverage; present observation needs and already accepted work, goals, methods and watches. General interruption does not require a contingency on each activity.
- Personally available relationships, permissions, expertise, expectations and dispositions, where their owning feature supports the relevant meaning.
- Installed world definitions for perceptible cues, supported meanings, priorities, condition lifecycles, method availability and finite resource allowances.
- The actual passage of the world's time and the expiry, correction, loss or withdrawal of relevant support.

An attention rule cannot read an unseen destination, an object's secret quality, a character's private plan, an unrecognized person's canonical identity or another witness's private observations. A world may explicitly grant another sense or information-sharing capability; that capability must actually supply the evidence first.

### Outputs

The possible outputs are independent:

| Output                                       | Required meaning                                                                                                                                                         |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Notice                                       | A personally acquired fact or event. It can exist without closer observation, new thought or lasting memory.                                                             |
| Current reason                               | Why closer observation could help, with evidence, priority, demanded detail and validity.                                                                                |
| Selection, continuation or release of detail | Which eligible candidates currently receive optional detailed observation/retention, and why.                                                                            |
| Matched condition                            | One supported watch occurrence or continuing-condition transition, including unknown/incomplete outcomes where appropriate.                                              |
| Reconsideration opportunity                  | A meaningful unresolved choice for the observer's existing controller. This is not a promise of a paid call or a particular answer.                                      |
| Accepted response                            | A choice admitted through ordinary agency: continue, ignore equivalent repetitions, look, listen, investigate, speak, help, retreat, pursue or another supported action. |
| Personal account                             | Only actual acquired evidence, acknowledged gaps and the character's distinct interpretations, under the memory owner.                                                   |

The observer may receive none, one or several of these outputs. A notice does not automatically produce all later outputs. A repeated position update may refresh useful steering without creating a new decision or permanent memory.

## 3. Selective sensing and acquired evidence

[Sensory admission](sensory-admission.md) defines the preceding stage: ordinary background activity can be represented as a coarse sound or motion summary before any individual observation exists. Salience and active observation needs select which signals deserve individual detail. Physics and navigation still process actual bodies; they do not have to disclose every body to cognition. This is a prospective sensing policy with declared lost detail, applied consistently rather than switched on when the server is busy.

Physical sensing determines what is available. The attention system cannot increase a sense's range, see through cover, understand unheard words or acquire the past. Required bodily consequences, exact directed communication and other mandatory evidence retain their existing owners even when optional detail is occupied.

Broad awareness and sustained detail differ. Broad current evidence may include a person at the counter or only anonymous movement in a busy region. A coarse summary does not imply that every member was individually seen, identified or recorded. Detailed tracking may retain their received movement while a pursuit or meaningful watch needs it. When that reason ends, ordinary background presence does not keep consuming detailed tracking merely because it is the highest remaining candidate.

Already acquired event/history eligibility is not suppressed just because a character is busy. The rejected busy-worker experiment is not reinstated. This distinction also does not require an exhaustive movement history for every visible body: continuous route retention has its own selected-detail requirement. A witness can retain a supported opening, greeting or injury while having no record of the intervening ordinary movement.

A change to the observer or surroundings can matter as much as movement by a subject. Turning, waking, a changed sense, a door opening, changing light or an obstruction moving can expose a stationary person. The new fact is what is now acquired; earlier unseen activity is not backfilled.

### Evidence quality

Detection, localization, classification, recognition and understanding are separate. Hearing a blast without knowing its source can be highly attention-worthy. Seeing a cup in excellent detail can be unimportant.

Better evidence can support a stronger or more specific reason: the observer may distinguish flames from reflected light, a hand opening a lid from a lid already open, or a familiar guard calling for help from unintelligible shouting. This changes what the observer can conclude. There is no general bonus merely for “seeing clearly.”

Confidence is not universal multiplication by a probability. Uncertain but potentially severe danger can justify checking or precaution. Identifying a culprit, attacking someone or accusing them still requires that action's own evidence and agency judgment. A weakly localized warning never becomes an exact target because its priority is high.

## 4. Reasons replace arbitrary accumulated points

### One common ranking

Each active supported reason receives a priority from the installed world policy. The generic sensory reason uses the received salience and personal novelty/disposition defined in the world profile; personal relevance and actual danger can independently supply stronger reasons. The named bands are reusable policies, not an exhaustive list of event combinations. A candidate's priority is the **maximum priority of its active reasons**. There is no addition for the number of updates, descriptors, matching definitions or witnesses elsewhere.

Priority means “how valuable or time-sensitive is the next useful observation of this candidate?” It is not probability, moral judgment, affection, hostility, narrative importance or the value of an entire future action.

A reason identifies:

- The candidate and the personally supported observation that makes it applicable.
- Any actual concern or accepted work it serves.
- What useful information is sought: register the occurrence, check an uncertainty, update a moving target, observe a work state or maintain a supported warning.
- Whether that demand is brief or continuing, what makes it eligible, and the conditions for acknowledgement, expiry, suspension or clearance.
- Its priority and whether a response opportunity is imminent enough to bypass ordinary focus stability.
- What would constitute meaningful new evidence or escalation after a prior response.

These meanings must be inspectable. A number without a source-supported explanation is insufficient.

### Reusable sources of relevance

| Reason family                          | What establishes it                                                                                          | Examples                                                                                                                       |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
| Immediate harm or danger               | Personally supported injury, dangerous exposure, imminent contact or another installed hazard interpretation | Someone burning nearby; an arrow entering a supported danger scope; a companion falling.                                       |
| Accepted work needs information        | Actual work binds a subject, result, place or opportunity                                                    | A pursued person; the current workpiece; an expected recipient arriving.                                                       |
| Something affects a protected interest | An observed interaction concerns an actually bound subject or place                                          | Opening watched supplies; approaching a protectee; damage to a defended gate.                                                  |
| Personally meaningful communication    | Acquired address, understood request, known signal or reply connected to a supported concern                 | An ally asks for help; a customer answers; a warning interrupts work.                                                          |
| An opportunity is closing              | A supported process or observation supplies a known response window or consequence                           | A temporary opening in a defense; a supported material process reaches a useful state; a route is about to become unavailable. |
| Striking or unexpected change          | Received intensity/change and the observer's supported expectation make a brief check useful                 | A distant blast; a sudden collapse; an unfamiliar mechanical noise.                                                            |
| Positive interest or discovery         | An actual interest or a finite opportunity to inspect unfamiliar surroundings                                | A useful demonstration; unusual wildlife; a striking view; a sought tool.                                                      |

A merchant who starts pursuing a thief uses the same pursuit reason as a guard. A guard making a tool uses the same workpiece reason as a craftsperson. Adding a new sword, recipe or container does not require a new occupation-specific attention algorithm.

The priorities may change when relevant circumstances change. Chasing a nuisance and stopping a person visibly about to injure someone have different stakes. An expected authorized opening can satisfy a watch without implying a problem. A statement that an act is urgent cannot create a deadline the mechanic does not expose.

### Immediacy and the counter example

An immediate change matters because it affects an accepted concern now or closes a real opportunity to respond. A watched container opening supplies a state transition; the watch supplies personal relevance; a supported risk of loss or immediate harmful interaction can supply a more urgent reason.

There is no unexplained “near the counter” addition. Nearness can matter through supported reach, time to contact, actual interaction, or perception. Simply standing nearby is neither theft nor urgency. If no consequence or response window is known, the observer has a relevant observed change, not an invented emergency.

### Same cause, different support

A hand moving, a lid rising and an observed closed-to-open transition may support one opening. Multiple observations can establish who acted and what changed without adding three task-relevance bonuses.

Separate reasons remain available. The opening can match a watch and expose a dangerous process. The candidate uses the stronger current priority; ending the danger does not erase a still-valid watch. Independent accepted tasks each retain their required completion or notification even if attention computation is shared.

Independent evidence can support a more consequential interpretation. Ordinary cognition can infer possible fighting from a help call and acquired impact-like sounds, and accept a concern or response on that basis. A finite authored rule may also recognize a specifically supported signal, but no built-in help-plus-combat rule or automatic battle score is required. The result retains the evidence and uncertainty; it is not an unbounded sum of sound events.

## 5. Eligibility, capacity and stable selection

### Being highest is not enough

A candidate is eligible for optional detail only while a useful declared demand exists and the required observation is possible or meaningfully investigable. Background motion may be noticed without any sustained-detail demand. Empty detail capacity may remain empty.

A newly seen unfamiliar object can receive a brief discovery opportunity without any predeclared personal interest. This gives characters a way to encounter unexpected possibilities. It is finite and does not itself guarantee reflection, a reply, learning or permanent retention.

A reason that only asks to register an already received fact can be satisfied without taking a continuing tracking slot. A reason asking for further inspection can offer an actual observation method. Satisfying the demand ends its special claim; unchanging presence does not automatically renew it.

### Capacity

The observer's installed profile supplies finite detailed-observation capacity. The bundled ordinary profile retains ten slots at Focus 50; this design does not replace the slot system. There is no universal one-subject limit. Each independently tracked person/object uses its own slot. A regional summary uses one slot only for the summary and supplies no exact tracking of its members. A record concerning a container and two people may support several separately ranked detail demands. Multiple selected candidates can coexist when the observer's senses and real work permit it; the [world profile](../../worlds/base/perception-and-attention.md#selection-and-detail) owns its concrete capacity.

A capacity slot does not prove simultaneous physical coverage. Following two people visually may be possible while both occupy the supported view; monitoring opposite directions may require turns and honest gaps. Hearing a sound can coexist with seeing a runner. A requested observation that needs an incompatible turn must pass ordinary action admission.

A pursuit or watch that requires maintained individual tracking uses the same finite detail allowance. Compatible demands about the same observer-local subject and observation method share one allocation; multiple concerns do not duplicate a track. A report-only event watch can receive its admitted occurrence without maintaining a track. Accepting 32 rule bindings does not grant 32 tracking slots: reserve required detail at work admission or refuse the unsupported promise. Actual loss or displacement of promised detail is a reported coverage gap under the watch owner.

Mandatory physical effects and required one-off personal evidence do not compete for optional slots. If more genuinely important subjects exist than can be examined, the character has incomplete detail. Priority cannot create additional eyes, exact knowledge or a fictional absence.

### Replacement

The selected world specifies an ordinary replacement margin. Existing useful detail survives near-equal fluctuations. A meaningfully stronger challenger can replace the lowest-priority compatible optional allocation; an immediate supported emergency bypasses ordinary inertia. Equal ordinary priorities favor continuity; pending comparable demands receive fair opportunities when the current demand is served or ends.

No minimum hold delays registration of new evidence, bodily protection, urgent communication or an independently due native reaction. There is no universal two-second attention-switch timer. If a world chooses an optional dwell/stability rule, its scope and urgent bypass must be explicit.

Selection uses current reasons, not a running score total. An unchanged runner does not gain priority by moving at a higher update rate. Re-ranking is warranted by a changed reason, eligibility, coverage, concern or deadline—not merely because another simulation interval passed.

### Discovery and fairness

Quiet novelty must remain discoverable during compatible spare capacity or genuinely free intervals. It must not eventually outrank an ongoing emergency through an unlimited age bonus.

A discovery allowance is an allowance for optional work, not an untouchable physical-observation slot during danger. When urgent work occupies all available detail, discovery can wait. Its waiting status neither buys recurring paid thought nor promises examination before departure. This intentionally permits a meaningful surprise to consume all optional detail when necessary.

## 6. Attention supplies evidence; cognition chooses the response

A sufficiently salient or personally relevant new observation can create a general cognition trigger, whatever the character is doing. No pursuit, recipe or other activity enumerates every event that could interrupt it. Activities continue to define only their own actual requirements and interruption consequences, such as whether looking away is compatible with the current work phase.

Attention **attracts consideration** by selecting an observation or offering a choice. It does not take control of the body, replace a goal, pause movement or install a thinking action. All ordinary distraction responses use the existing cognition and action-options system.

### General cognition handoff

Create or update one observer-local pending opportunity when acquired evidence presents a new unresolved choice under the installed priority policy. Supply:

- The actual evidence or coarse summary, its original times, uncertainty and known gaps.
- The reason it may matter, any relevant personally supported concern, and which facts remain unknown.
- The current work and its actual continuation/interruption constraints.
- Ordinary available actions and their current preconditions, including compatible looking/listening, investigation, immediate action, continuing without response, and a supported finite instruction to ignore equivalent cues.

Once a material revision qualifies for consideration, its pending decision reason is separate from its brief detail demand. It retains the qualifying priority and evidence through the world's finite pending-opportunity lifetime even if the one-second observation demand ends. Correction, actual resolution, loss of its purpose, successful handling or its own expiry can retire it; ordinary detail expiry cannot. The actor receives historical times when live support has ended.

A detail-slot change alone does not require cognition. Equivalent updates to a pending opportunity coalesce. Native controllers and reasoning NPCs use their existing decision owners; a meaningful opportunity is not a promise of a paid model call. The controller can act immediately when its information suffices or choose an ordinary information-gathering action first. A successful decision records which evidence it handled. Provider failure, a missing answer or exhausted funding records no choice to ignore.

While a decision is queued or running, current work proceeds under its existing rules. Genuine native protection or bodily effects may still interrupt it. Attention adds no pause, one-second assessment, fallback movement or automatic resumption. A late action proposal is checked against current evidence, work and authority. If the source has disappeared, the proposal has only historical evidence and whatever current observations independently exist.

### A nuisance chase and a noise

The guard hears a new salient blast while pursuing someone. The observation can reach cognition promptly even while the pursuit retains a detail slot. Cognition may continue chasing, ask another guard, immediately help, or choose an ordinary look/listen/search action. Only that chosen action and its mechanical compatibility determine whether the guard slows, stops or turns. The guard made no earlier decision about how every possible interruption should be handled.

An understood help request can relate to a duty or known person. Generic grouping may present it beside nearby impact-like sounds. Cognition can judge that another incident deserves a response; a guard stopping an imminent attack can instead continue that intervention. Their physical evidence and action choices remain distinct.

If an actual turn or obstruction removes the runner from sight, steering uses only still-valid acquired position/motion and the ordinary last-seen continuation. Retaining a pursuit reason cannot supply the hidden turn behind a stall. Reacquisition requires supported association; similar clothing does not silently substitute another person.

### What ends or continues

A brief observation demand ends when served or expired. Its received evidence remains historical under the memory owner. A still-supported danger, actual watch or chosen investigation supplies its own continuing reason. Losing a slot does not itself cancel work; stopping work does not erase prior evidence. Resumption, lost progress, elapsed deadlines and changed resources follow the selected action's existing rules.

## 7. Surprise, looking and thinking

| Meaning                             | Behavior owner and result                                                                                              |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Sensory salience                    | The sense estimates how strongly the received signal stands out against its physical surroundings.                     |
| Unexpectedness or novelty           | Personal expectations and prior handling affect attention, without changing the physical signal.                       |
| Bodily startle or protection        | Existing body/emotion/combat rules apply their supported effects; attention introduces no new reflex.                  |
| Registering a warning               | Preparedness records actual prior warning under its own timing and scope.                                              |
| Thinking about the cue              | Existing cognition chooses among currently available ordinary actions. There is no separate timed assessment mechanic. |
| Looking, listening or investigating | An actually selected action has its own physical coverage, duration, interruption and completion rules.                |
| Waiting for a service               | Technical latency supplies neither a fictional pause nor evidence of a decision.                                       |

A character may take time to look before acting because the chosen look action actually takes time. Another may respond immediately or keep running while listening. These outcomes do not need a predefined interruption policy for each activity. Existing deliberately chosen combat reactions and native creature behavior retain their separate owners.

### Direct control

The human controls voluntary movement, camera, speech and action choices. Important cues can be presented and actual authored bodily or psychological effects can apply under their existing owners. Attention itself does not seize the camera, cancel an input, impose fear, select a target, reveal an enemy or choose a rescue. The emotion owner's selected rules for native psychological interpretation during direct control remain authoritative.

Automatic focus presentation must preserve permitted information and offer accessible alternatives. A sound cue's visual equivalent must retain its actual uncertainty rather than draw an exact marker on an unknown source.

## 8. Grouped observations and interpretations

The sensory stage may supply one coarse regional disturbance instead of individually resolving every contributor. Already acquired cues can also be presented together when their supported locations and times are compatible. The precise grouping contract is in [sensory admission](sensory-admission.md) and its [technical counterpart](../../projects/perception-and-attention-tech-design.md#received-sound-groups).

A group means that these observations occupy a compatible perceived region and time. It does not mean one source, one event, a fight or a shared intention. For example, an understood help request and repeated ringing impacts can be considered together. Ordinary cognition may infer possible fighting. A forge and an unrelated caller in the same direction remain a valid alternative explanation.

The group retains original evidence and uncertainty. It must not reveal unheard words, an exact source position, the number or identity of contributors, or a shared cause from private server data. Combining uncertain bearings does not triangulate a source unless an independently supported association justifies that operation. Opposing directions cannot be averaged into a fictitious source between them.

### Corroboration and conflict

Independent actually acquired evidence can support a stronger personal concern. Repeated descriptions of one occurrence do not become corroboration. A finite authored combination must declare its supporting facts, relationships, time window and fallible conclusion; ordinary cognition need not enumerate all combinations in advance.

Conflicting evidence remains visible as conflict. New recognition can associate a previously anonymous observation without replaying its occurrence. Testimony retains its status as a claim, and an interpretation cannot supply fresh sensory evidence of itself. Different witnesses can interpret the same disturbance differently.

A bounded summary is a way to present evidence, not permission to replace required exact records or to group multiple physical events into one authoritative world event. An expired summary means it is no longer current; it does not prove that an incident ended or that an unheard participant was safe.

## 9. Repetition and continuing conditions

An occurrence and an ongoing condition have different lifecycles. An opening is a change; being open is a state. Repeated samples of an open box do not create more openings. A second witnessed closing and reopening is a new occurrence.

A continuing condition has true, false and unknown outcomes:

- First supported truth follows the condition's initial reporting policy.
- Continued truth maintains the same condition and updates useful support without repeating onset.
- Supported escalation can create a new response need while preserving the same underlying condition.
- Supported false/clear evidence starts any authored clear interval.
- Missing coverage, partial checks or exhausted optional analysis is unknown. It cannot clear or rearm the condition.
- Rearming requires the declared supported clearance; returning to view or loading a save alone does not satisfy it.
- Ending the concern releases future monitoring. This ends the watch, not the world condition or past evidence.

Changes to either participant can affect an approach. A moving protectee approaching a stationary hazard is as relevant as a hazard approaching the protectee. The meaning still depends on received relative evidence, not hidden routes.

### Repeated distractions and deliberate spam

Physical salience and personal repetition are separate. An equivalent scream keeps the same physical salience when received signal, background and capability are unchanged. More simultaneous noise can itself change masking. Prior handling reduces the attention demand; it does not turn down the physical sound or erase its effect on hearing.

Maintain one personal disturbance episode for equivalent received activity, using supported signal family and perceived region/association. Hidden source IDs, fresh network requests and alternating indistinguishable speakers do not establish novelty. Each episode retains what materially changed and which revision is pending, handled, ignored or unresolved. The [world profile](../../worlds/base/perception-and-attention.md#repetition-and-cognition-admission) defines novelty recovery, a finite ignore duration and general unsolicited-decision pacing.

- First meaningful received evidence may invite consideration.
- Equivalent repetition updates current presence/recurrence without renewing a brief demand or starting another cognition job.
- A successful choice to continue or act marks that evidence handled. An explicit ignore choice additionally names the received pattern/region or supported source, its finite duration and exceptions. It cannot suppress all future danger.
- New actual injury, supported escalation, a newly recognized relevant person, a new understood consequential request, or failure of the chosen response can reopen the choice. A different hidden event ID or one more identical clash cannot.
- Ignore expiry restores eligibility but creates no event or automatic thought. Continuing equivalent activity alone does not periodically force another model call.
- Novelty recovers only through the world's defined consecutive supported quiet interval. Each equivalent received repetition resets quiet progress to zero; unknown coverage also resets that proof rather than accumulating disconnected gaps. Missing coverage is unknown, not quiet. Rotating the observer or losing and reacquiring the same unresolved activity does not reset handling.

Keep at most the existing active cognition request and one coalesced pending sensory opportunity per observer. A request already in flight keeps its captured inputs; later meaningful evidence enters the pending opportunity. Old equivalent samples do not build a queue. Finite active episode and handled-pattern storage uses the declared overflow summary and eligibility rules, so cycling through hidden identities or evicted entries cannot force unbounded jobs.

Fifty people repeatedly screaming can produce loud continuing commotion, mask conversation and cause meaningful initial choices. It must not produce fifty new prompts per listener per repetition. Real separate attacks, injuries and exact communication retain their actual costs and guarantees; this feature does not claim constant work for unlimited meaningful actions. A character who ignores shouting can still be injured or choose to confront the disturbance later through an independently justified decision.

## 10. Continuation, records and failure

### Concerns and work

Starting, completing, canceling or replacing accepted work changes the reasons it supports. Changing permission, a known obligation or an observed work result can change interpretation even if no body moves. Revocation ends future authority; it does not undo an already committed physical effect.

A subject leaving or becoming unobservable removes unavailable live detail. A last-known region, remembered request or finite investigation can remain meaningful. No continuing reason guarantees current coordinates.

Observation methods retain their existing finite deadlines. Focus changes, control handoff, reconnect and repeated instructions do not silently renew a watch. A requested extension requires actual acceptance through the owning method.

### Memory and learning

Record actual source distinctions: observed action, current aftermath, heard testimony and personal inference. Being next to an open box later does not prove who opened it. A spectator may recount the opening without knowing the whole chase.

Detailed history starts with real acquired support when selection begins; it does not import another witness's earlier track. Learning from a demonstration grants only what the knowledge owner permits. Watching a device work does not automatically reveal its internal design or manufacturing method.

Attention selection itself is not a lasting-memory reason. Memory pressure, forgetting and correction keep their separate rules. Omitted optional detail is explicit where a later account would otherwise imply complete coverage.

### Persistence and time

Saving and restoring preserve active concerns, accepted work, original deadlines, satisfied occurrences, continuing-condition state, incomplete coverage and admitted response outcomes. Restoration is not a new opening, a fresh alarm, another help request or a renewed free opportunity. Current sensory support must still meet the owning sense's restoration rules.

Pause freezes game-time lifetimes. Acceleration advances the same world time; it does not silently multiply opportunities or grant extra observations between samples. Technical timeouts retain their distinct host-time meaning.

Definition changes preserve historical evidence. They affect future monitoring under explicit activation terms and cannot reinterpret a previous unheard act as witnessed. Removing a required capability makes dependent work unavailable rather than silently substituting another sense or meaning.

### Capacity and unavailable capabilities

Required physical outcomes, exact accepted communication/monitoring and already acquired personal evidence remain intact under optional attention pressure. Coarse ordinary background acquisition has the explicitly declared fidelity of its sensory policy; it is not a failed promise of individual detail. Optional checking may be incomplete or deferred; that must not be reported as a completed negative search or intentional disregard.

Voluntary watches that cannot be supported within their declared scope must be refused before acceptance, or offered a narrower scope requiring acceptance. The system must not promise coverage and quietly discard matches. Unexpected failure after acceptance yields explicit incomplete/failed coverage, preserves committed results and follows the accepted continuation.

No model service is necessary to receive evidence, apply an already selected native continuation or expire a completed brief demand. Rich new interpretations can await an independently justified decision. Outages preserve the distinction between unknown, declined, not yet considered and technically unavailable.

## 11. Functional performance requirements

Adding definitions irrelevant to an observation must not make each witness evaluate those definitions. Adding fifty wound interpretations must add no wound-specific work to an ordinary walk. A new definition about another watched object must not be considered merely because both objects are containers.

Broad ordinary perception must aggregate or reject sources before making one personal record per observer–source pair. Work may still grow with changed physical sources and regions, selected detail, real recipients, affected active concerns, supported cue combinations and distinct required results. A crowded battle can legitimately cost more than an empty road. A larger installed catalogue can cost more to load, validate and store; that does not authorize recurring catalogue scans.

Normal pursuit must update useful current observations without reselecting the pursuit, rebuilding unchanged appearance, rereading full history or invoking a model on each movement. Only supported current observations may steer it. The selected world's [fast-pursuit target](../../worlds/base/perception-and-attention.md#responsive-pursuit) applies to admitted pursuit work, not every visible subject.

Increasing expressive content, witness count, active-interest count and cue rate are separate acceptance dimensions. The [technical design](../../projects/perception-and-attention-tech-design.md) specifies mechanisms and honest complexity; the [scenario collection](scenarios-and-acceptance.md) specifies the gameplay and growth comparisons. No speedup or population capacity is established by this specification.

## Maintained records

[Collection, decisions and dependencies](README.md) · [Authoring](authoring.md) · [Acceptance](scenarios-and-acceptance.md) · [Implementation](../../maintainers/events-perception-and-reactions.md#epr06--persistent-stimuli-and-bounded-actor-local-relevance) · [Limits](../../limits/perception-and-attention.md) · [Technical design](../../projects/perception-and-attention-tech-design.md)
