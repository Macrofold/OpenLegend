# Perception and attention in the base world

**Specified target; implementation and gameplay qualification pending.** These are reversible game settings for the [common feature](../../features/perception-and-attention/README.md). They are not measurements of human psychology or claims about current runtime capacity.

This profile owns sensory salience, personal attention priority and cognition-admission tuning. [Attention and investigation](attention-and-investigation.md) retains physical methods and their deadlines; [vision and gaze](vision-and-gaze.md) retains actual looking; [psychological reactions](psychological-reactions.md) and [combat](combat.md) retain startle, warning and preparation. No setting below replaces those laws.

## Reasons and priority

Use a 0–100 priority scale. The score orders the next useful observation; it does not choose an action or probability. For each candidate take the maximum supported current reason. The table lists every named relevance band selected for this profile, not every possible event combination. The generic salience rule below covers a newly distinguishable cue without a named concern; ordinary cognition can interpret combinations and choose a response. A specifically authored concern can choose another value within the scale and must disclose its supported basis.

| Supported reason                                                                             | Priority | Demand and qualification                                                                                                                                                     |
| -------------------------------------------------------------------------------------------- | -------: | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Immediate supported serious danger to self or a currently affected protectee                 |      100 | Prompt native protection remains independent; useful danger observation outranks optional work. An actual threat/response opportunity is required.                           |
| Clearly supported serious harm happening nearby                                              |       95 | Continuing attention while the danger is personally supported or a chosen finite response needs it. A person visibly burning is an example if that physical mechanic exists. |
| A serious possibility adopted through a supported personal interpretation                    |       90 | Supply the evidence and uncertainty to ordinary cognition or an adopted finite concern. Coarse sound grouping alone cannot assign this band.                                 |
| Understood urgent help request connected to an actual duty, relationship or accepted concern |       85 | Prompt consideration and finite follow-through; a request remains testimony. Unknown speaker identity does not forbid understanding the request.                             |
| Important supported opportunity is about to close                                            |       80 | Attend while the owner's real response window applies. Ordinary tasks with no such window do not qualify.                                                                    |
| Novel salient cue with no stronger personal reason                                           |    40–75 | Use the generic capture calculation below, with an explicit brief lifetime. Distant source energy alone does not qualify.                                                    |
| Relevant unexpected change to the subject of an accepted watch                               |       70 | Register/inspect the change; continue only for an unresolved purpose. Seeing access to watched supplies does not establish theft.                                            |
| Current chosen pursuit or work needs useful continuing information                           |       60 | Maintain information while the accepted work remains applicable. A pursuit of an imminent attacker also has the stronger actual danger reason.                               |
| Expected relevant work change, ordinary direct request or personally expected result         |       50 | Register or handle the result; no automatic continuous tracking of the source.                                                                                               |
| Useful positive interest or unfamiliar phenomenon                                            |       25 | Finite optional examination when capacity permits. Interest does not grant knowledge or a reward.                                                                            |
| Background movement with no further demand                                                   |        0 | Broad observation may change; no sustained-detail entitlement is created.                                                                                                    |

There is no separate clarity, distance, number-of-observations or familiarity addition to personal relevance. Physical attenuation, masking and received features affect sensory salience before that ranking. Supported familiarity and knowledge can establish who is asking, what a signal means, or why a concern applies. They cannot identify an unknown source through hidden truth.

A known expected authorized access can use the expected-work band or satisfy its watch immediately. If the person was explicitly asked to report every opening, the opening is still reported. The absence of a theft interpretation does not cancel that accepted obligation.

An unsupported hypothetical harm does not use the serious-danger band. An uncertain but acquired alarming cue can still receive the brief-check band or support a finite possible-incident concern. A directly experienced injury and an actually observed new threat remain eligible despite prior harmless alarms.

## Sensory salience and general attention

Salience `S` is a 0–100 receiver-level score describing the physical signal that survived the installed sense. It is not sound pressure, visual detection probability, perceived danger or personal importance. Use `S = max(contrast, abruptChange, distinctiveCharacter)`; unsupported components supply no positive score. Detection/feature requirements still apply. A private signal upper bound can select work, but cannot become an acquired fact.

### Hearing

Use the [physical-sound](physical-sound.md#reception-masking-and-species-traits) received level `L`, competing background `B`, hearing floor and detector threshold `D`. The margin is `M = L − max(B, hearingFloor)`. All sources contribute to physical background in linear energy; salience does not add dB values or lower the hearing floor. The initial profile remains broadband and direct-path; frequency-selective masking is not implied.

| Component             | Selected calculation or qualification                                                                                                                                            |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Contrast              | `clamp(20 + 4 × (M − D), 0, 100)` after actual strong or accumulated detection.                                                                                                  |
| Abrupt change         | 60 for an acquired onset or rise of at least 12 dB supported by the source/path transition and prior coverage; a resample, reload or new observer is not that transition.        |
| Distinctive character | 75 for a received rough vocalization; 35 for ringing-like; 15 for contact-like; 10 for ordinary voice-like; zero without a supported class. Take the strongest applicable class. |

The [physical-sound profile](physical-sound.md#received-features-classification-and-localization) owns rough-vocalization features and the received classifier. Its scream-like acoustic hypothesis is independent of sex, identity, sincerity or actual injury. A supported vocalization's physical duration comes from its admitted source/action, never a caption. Current instantaneous speech does not become a continuous masker. A timed vocalization producer is a required source capability for sustained-screaming qualification, with the existing speech timing owner retaining linguistic utterances.

For example, at human margin 3 dB, the contrast score is 32. Ordinary voice-like character adds nothing above it. If the received feature intervals actually establish rough vocalization, salience is 75. Complete masking prevents that classification; its label cannot rescue an inaudible sound. At the same physical inputs, repetition leaves salience unchanged. If the market gets louder, masking and salience can change.

### Vision and other senses

Vision first applies its existing range, field, light, occlusion and received-patch law. The salience layer requests only the following physical comparisons at supported samples; it does not equate fine-detail quality with importance:

- Contrast change: `100 × clamp(abs(Cnow − Cprevious) / .6, 0, 1)`, using the visual owner's luminance contrast and an actually covered previous sample. Unknown previous coverage supplies no change claim.
- Motion contrast: `100 × clamp(distance(angularVelocityCue, backgroundVelocityEnvelope) / 90 degrees per normal second, 0, 1)`. Use the distance outside the received background's two-dimensional angular-velocity bounds in the same view region, excluding the evaluated cue/group; motion inside those bounds has zero contrast. Shared receiver rotation is removed from both. Unsupported background motion supplies no comparison.
- Distinctive character: 55 for a received emissive patch with contrast at least .6; otherwise zero. This establishes conspicuous light, not fire, harm or magical meaning.

Use the strongest supported comparison. A newly acquired ordinary static object with none supplies salience 25 and can enter spare discovery capacity; it creates no automatic cognition call. An accepted watch, chosen target or personal consequence can bypass the generic salience gate while still requiring real sensing. Contact and other installed senses declare their own bounded physical normalization; they do not inherit decibels or human visual values.

### Generic capture and cognition

For unbound incidental detail, the initial salience gate is **30**. The generic reason priority is `round((25 + S / 2) × novelty)`. First unhandled material evidence uses novelty 1; repeat handling and recovery are below. A brief reason retains the novelty value with which its current material revision was admitted until served or expired, so an equivalent refresh cannot erase or renew it. Personal concerns and actual supported danger independently retain their priorities; take the maximum supported reason.

A new unresolved generic sensory choice reaches ordinary cognition at priority **60** or above. Explicit communication, required work results, watched-condition reports and other existing personal-choice routes keep their own eligibility rather than being forced through that threshold. Lower-priority evidence can remain available to a later independently justified decision or finite optional observation. No salience or priority value directly chooses a bodily action.

## Selection and detail

Use the installed Focus attribute on its 0–100 scale. An ordinary human-like profile has capacity round(5 + effective Focus / 10), or 5–15 detailed subjects; missing authored Focus uses 50, giving ten. An explicit actor profile override must be finite and admitted under the same capability/resource rules. This is a detail allowance, not proof of ten simultaneous directions of sight, a visibility cap or a memory promise.

Required personal evidence and native effects are outside optional slot competition. Allocate useful currently supported demands by priority, preserving actual bodily compatibility. A brief register-only demand needs no sustained slot once served.

An ordinary challenger replaces a lower-priority optional incumbent when its priority is at least **5 points higher**. At equal priority retain an incumbent while its demand remains useful; after a brief demand is served or an ordinary demand ends, admit the oldest comparable pending demand, with stable personal acquisition order as the final tie-break.

A supported reason at **85 or higher**, or an independently supported response deadline that would be missed by waiting for ordinary stability, bypasses the replacement margin against a lower-priority incumbent. Equal-priority emergencies use the earliest supported response deadline, then continuation and stable personal acquisition order. A known deadline precedes an unknown one only among equal-priority candidates; an unknown deadline is not infinite safety.

There is **no compulsory minimum hold** before replacement. Received urgent evidence is considered at its actual acquisition boundary. This does not promise that a physical turn, a fresh sensory sample, a model call or a new action completes at that instant.

Quiet discovery uses compatible spare capacity and the existing genuine-free-interval policy. No discovery slot is protected against an immediate emergency. A waiting novelty gains no unbounded age bonus. Ordinary independently justified thought can include unfamiliar material even if it never won continuous detail.

## Lifetimes and grouped observations

Durations govern evidence and observation needs; there is no dedicated assessment duration or compulsory stop-to-think action.

| Policy                                | Starting value                                                | Exact meaning                                                                                                                                                                                                                                |
| ------------------------------------- | ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Brief generic capture                 | Up to **1 normal-play second** from acquisition               | Ends earlier when the requested observation is served. Equivalent updates do not renew it. Cognition may still receive historical evidence after it expires.                                                                                 |
| Pending generic cognition opportunity | Up to **10 normal-play seconds** from first eligibility       | Retains its qualifying score/evidence independently of brief detail expiry. Handling, correction, actual resolution or lost purpose can end it earlier. Equivalent repetitions do not extend it. Technical expiry is not a choice to ignore. |
| Regional sound bundle                 | **3 normal-play seconds** from its first acquired cue         | A fixed presentation/grouping window. It does not make its members one source or incident and does not restart an equivalent disturbance's novelty.                                                                                          |
| Inactive disturbance closure          | **2 normal-play seconds** of supported absence                | Close current activity; lack of observation cannot prove quiet. Keep prior handling for novelty recovery.                                                                                                                                    |
| Unresolved adopted concern            | Default **10 normal-play seconds** from genuinely new support | Applies only when a supported interpretation or chosen concern has this finite policy. No automatic battle inference or periodic new thought.                                                                                                |
| Approach-condition clearance          | Default **2 normal-play seconds** of supported clear evidence | Rearms that condition; it is unrelated to cognition or focus-switch latency.                                                                                                                                                                 |

Current selected work, exact watches and look/listen/inspect/search actions retain their own actual deadlines. Continuing detected danger lasts while its support and observation purpose remain valid; it does not disappear because a brief-cue timer ended. Physical sound itself lasts only for its real occurrence or interval. Historical bearing never becomes a current source position.

Convert normal-play values through the installed world clock at admission and retain game-time deadlines. At 60:1, one normal-play second is 60 game seconds. Pause freezes those durations; acceleration changes their wall-time passage. Model-service timeouts remain separate.

The nuisance-chase demonstration uses the general cognition route. A sufficiently salient blast supplies evidence while the current pursuit continues under its ordinary rules. The controller chooses whether to keep chasing, immediately respond, or use an existing look/listen/investigation action. No pursuit-specific contingency, automatic pause or one-second assessment is installed. The selected response determines any physical turn, interruption and later continuation.

## Repetition and cognition admission

Novelty belongs to the observer and the personally distinguishable disturbance. It is 1 for first unhandled material evidence, zero for equivalent continuation after that revision has been offered/served, and recovers as `min(1, supportedQuietSeconds / 30)` for a later equivalent occurrence. This is consecutive personally supported absence of equivalent received activity in the relevant observed scope, not a claim that the hidden source ceased. Every equivalent received repeat resets quiet progress to zero. Unknown coverage also resets the quiet proof; disconnected gaps cannot add up to recovery. A new bundle, lost/reacquired coverage, a different hidden source ID or a new technical event ID does not reset this state. A materially different observed consequence, relevant recognition or escalation creates a new revision with novelty 1; equivalent chatter, counts alone and minor intensity jitter do not.

A successful decision records its handled evidence even when the actor chooses to continue current work. The ordinary attention option to ignore equivalent cues defaults to **30 normal-play seconds**, with explicit received-pattern/region or supported-source scope. Repetitions do not extend that deadline. New own harm, supported imminent danger, relevant recognized participants, a consequential new understood request and failed chosen responses are outside that suppression. Expiry restores eligibility but supplies no new event or automatic cognition call.

For intensity-only escalation, compare against the greatest handled received level of the continuing episode; a rise of at least **6 dB** can create one new revision. A fall followed by a return to that same high level cannot repeatedly renew it. Visibility/danger changes use their actual supported condition or consequence, not a source's private label. Motion of the receiver alone does not become source escalation.

There is at most one new **generic unsolicited sensory** decision admission per observer per **2 normal-play seconds**. This is a bound on offered decision work, not a two-second pause, focus hold or promise of service completion. First onset may admit immediately. New supported urgent personal danger, actual injury, directed communication and required accepted-work results use their existing admission priorities. All routes still share the existing cognition scheduling and spending limits; no signal bypasses them by declaring itself urgent.

Equivalent cues update one pending opportunity rather than queueing jobs. A pending generic revision keeps its original qualifying score until its own ending condition, even after its short detail demand expires. Meaningful correction or actual resolution can change/remove it; a stronger current concern can raise it. When the generic interval permits another admission, require such a still-useful unhandled revision; a timer by itself does not produce a thought. An active request keeps its frozen evidence; later meaningful evidence coalesces into one pending sensory opportunity. Technical failure records no deliberate disregard and does not authorize an automatic paid retry.

Bounded handled-pattern storage preserves one coarse disposition when precise optional entries are evicted. It lasts at most 30 normal-play seconds from creation without renewal, and only within each recorded sense/program's original 1 m receiver-anchor scope. It may suppress an unfamiliar ordinary cue matching that program's coarse received-direction mask; this is an explicit loss of optional novelty precision, not learned certainty that the cue is harmless. The same 30-second consecutive supported-quiet rule, scope loss or expiry clears the applicable scope without manufacturing a new event. Specific live episode/ignore state remains valid under its own terms. It cannot call every newly encountered internal source novel because its old key was evicted. The [limits](../../limits/perception-and-attention.md) and [technical lifecycle](../../projects/perception-and-attention-tech-design.md#received-sound-groups) own exact state and grouping. These controls bound repetitive decision work while allowing fifty genuinely affected NPCs to make fifty independent choices about a new fire.

## Responsive pursuit

An admitted fast pursuit requests compact current observations of its actual target. The initial qualification target is **at most 0.10 normal-play second between due changed-target observation opportunities** while sensing and work are eligible. At 60:1 this is six game seconds. This faster demand belongs to that active pursuit and relevant dependencies; it is not a global update rate for everyone in view.

The sense still decides what was acquired at each opportunity. Samples state their time and uncertainty; no continuous intervening trajectory is inferred. Actual unsupported discontinuities, identity loss and occlusion obey the sensing owner's rules. After loss, the guard receives no hidden position or destination.

This is a provisional responsiveness target, not measured service capacity. Qualification must compare useful pursuit, sight loss, capture/escape fairness and complete CPU cost with the ordinary sensing profile. If it cannot be met within the admitted workload, the implementation is not qualified; silently following private coordinates or changing all sensing rates is unacceptable.

## Relationships to existing world content

The [first-playable people](first-playable-people.md) and [contested watchpost](contested-watchpost.md) supply actual motives and situations, not universal guard/shopkeeper scripts. [Gameplay priorities](../../repertoires/gameplay-priorities.md) favors useful making, survival, independent encounters and recoverable conflict.

An existing clay process does not gain an overheating deadline; fishing does not acquire a bite minigame; bodies and clothing do not become thermal targets through an attention example. [Heat and materials](heat-and-materials.md), [river fishing](river-fishing.md) and [skilled action execution](skilled-action-execution.md) retain their scope. When another supported mechanic supplies such a cue, this attention profile must handle it through the common inputs.

## Maintained records

- Feature: [Perception and attention](../../features/perception-and-attention/README.md).
- Implementation and qualification: [EPR06/EPR08/EPR09](../../maintainers/events-perception-and-reactions.md), [ATI04/ATI08](../../maintainers/attention-and-investigation.md).
- Limits and rationale: [PA-L01–PA-L06](../../limits/perception-and-attention.md).
- Technical counterpart: [Design](../../projects/perception-and-attention-tech-design.md).
