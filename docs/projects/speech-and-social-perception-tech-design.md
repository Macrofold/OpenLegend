# Speech and social perception: technical design

| Status      | Current progress                                                                                                                                                         | Last updated |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------ |
| In progress | Core speech, memory, admission, native sound and recipient controls are connected; new perception/acoustic targets and integrated/live/player qualification remain open. | 2026-10-28   |

**Implementation reference recorded:** `2026-10-21T07:03:31Z` (combined branch implementation/review).

This is the implementation design for the [feature specification](speech-and-social-perception-feature-spec.md). The accepted target changes ordinary speech, recognition, experience preparation and conversation coordination together. The status table and SPK tracker distinguish installed core behavior from pending extensions and qualification. Implementation, dependencies and unsatisfied acceptance belong to [SPK00–SPK11](../maintainers/speech-and-social-perception.md), not this document.

This pair selects the ordinary speech, recognition and animal sound-response slice of [ND16 — Hearing and communication beyond direct-path speech](../maintainers/needs-design.md#nd16--hearing-and-communication-beyond-direct-path-speech), whose existing source topic is [deliberate hearing extension boundaries](../hearing-and-speech.md#12-deliberate-extension-boundaries). The SPK01–SPK11 modules below implement that selected ND16 slice and its required memory/presentation integration; other registered hearing expansions keep their existing owners and disposition.

The integration extends the compact WorldComposer, captions, perceived Events reader and occurrence-time participant references. The [map sharing design](ground-navigation-directions.md#3-commit-what-each-listener-understood) adds a personal result of understanding a place reference. Existing verification evidence applies only to its recorded implementation and workload.

The accepted [shared NPC streaming feature specification](npc-speech-streaming-feature-spec.md) and [technical design](npc-speech-streaming-tech-design.md) extend this baseline with append-only public speech. [NST](../maintainers/npc-speech-streaming.md) owns the exact new lifecycle, generated-record, readiness, persistence, transport and UI implementation tasks; [streaming limits](../limits/npc-speech-streaming.md) owns their bounds. Preserve this document's shared source/address/recognition and complete-experience contracts in that implementation; no runtime completion is implied by either design.

## Shared integration dependency

The [shared stealth architecture](stealth-awareness-tech-design.md#shared-contracts) owns cross-module evidence, recognition, source association and per-fact freshness. SPK supplies linguistic payloads and addressing without creating its own identity authority. Native physical evidence precedes retention and optional cognition; sound-only actors use the same acquisition boundary with their existing native controller. Preserve exact occurrence order independently of any later nested reaction or awareness insertion. [Time and lifecycle](stealth-awareness-tech-design.md#time-and-lifecycle) governs new sensory/reaction deadlines. These are accepted targets; this document's runtime and qualification status remains as recorded below.

The [observer-specific perception technical design](perspective-perception-tech-design.md) supplies module A's concrete families, native ordering, association and retention rules. [PP01–PP07](../maintainers/perspective-perception.md) implements that shared owner; SPK01–SPK04/07 consume it for linguistic/sound-only payloads, introductions, presentation and complete retained source meaning. The speech-specific shape below is a family payload within the shared evidence contract, not an alternative identity or memory schema. Physical acoustic quality remains the acoustics owner's output, and choosing a reaction remains the attention/native-controller owner's decision.

The completed [general acoustic feature specification](acoustic-stealth-feature-spec.md) and [technical design](acoustic-stealth-tech-design.md) specialize physical source/group/interval proof, listener-local mixing, received features and precision, compact acquisition/retention and native handoff. The [physical-sound world policy](../worlds/base/physical-sound.md) owns selected authored values; [ACS](../maintainers/acoustic-stealth.md) owns implementation and qualification. SPK keeps speech emission, linguistic thresholds and direct addressing through the existing hearing owner; it does not create another propagation or animal response engine.

## 1. Design conclusion and source findings

Speech is one committed occurrence with a speaker, actual words and delivery, and at most one optional intended addressee. Each detector obtains its own permitted structured experience. A shared presentation layer expresses that experience for its owner, another permitted reader, an AI decision or an unobtrusive caption. A character decides whether to respond from that experience and their own circumstances.

The inspected preimplementation baseline already had useful parts of this flow. [Native speech](../../packages/domain/src/kernel.ts) emits an event; [speech perception](../../packages/domain/src/speech.ts) records listener-specific words; [response preparation](../../apps/server/src/response-context.ts) identifies addressed and overheard speech; [recall](../../apps/server/src/recall.ts) and [conversation compaction](../../apps/server/src/conversation-context.ts) can preserve speaker and recipient roles. These owners are extended or simplified, not bypassed with another event bus, chat memory store or generic agent framework.

The following preimplementation source findings motivated the connected core work. They are not current-main regressions or evidence that the core remains unimplemented; SPK records delivered scope and the pending A/ACS extensions. At that inspected cut:

- Native speech currently distinguishes an engagement-oriented command/event target from a separately recorded intended recipient. Listener address attribution also depends on sight and some intelligible words. The accepted target removes those dependencies and gives one field one meaning.
- NPC-generated speech requires an addressee, although player ambient speech can omit one. Both producers need the same optional-address semantics.
- Ordinary memory consolidation receives generic memory text after the full speech-awareness record has been discarded from its input. The saved text does not include the addressee. It therefore cannot reliably preserve a relationship that its input omitted.
- Current recognition accepts authored acquaintances and continuous encounters, while later ordinary encounters lose the association. Optional recall also uses possession of a learned name to decide whether some episodes remain individually distinct. The accepted recognition contract separates identity, familiarity, evidence quality and naming; the shared stealth design governs uncertain recognition and first-hearing source association.
- Ordinary speech automatically starts, joins and merges conversation membership, and several context, history and early-reply checks use that membership as a dependency. Those dependencies must be replaced before removing the membership owner.
- Ordinary animal hearing is gated by human-style memory eligibility. Remove that gate while retaining native control and disabled cognition; deliver short permitted sound experience directly to the selected native response owner.
- The player ambient-speech route can presently bypass the AI-availability restriction used by other freeform interaction. Availability must agree across the menu, composer and server admission.

### The consolidation defect being repaired

**Historical preimplementation diagnosis; installed core repairs are recorded in SPK.**

The inspected preimplementation consolidation path was: speechDescription writes a personal sentence without the recipient; awarenessMemory and SQL hydration put that sentence in MemoryRecord.summary; maintenanceBatch selects only the generic memory; consolidationRequests sends its text and limited metadata. ExperienceSummary then retains prose and source/entity IDs. Later generic summary recall does not traverse those IDs to restore speaker/addressee roles.

The stronger current-conversation path does not close that gap. A newest-speech retention pool, a source that has not yet consolidated, or wording that happens to name the recipient can mask it. The repair is to carry the complete selected perceived experience through every transformation, not to add another prompt reminder to a text-only input.

Sources: [speech recording](../../packages/domain/src/speech.ts), [native experience conversion and consolidation](../../packages/domain/src/experience.ts), [SQL hydration and maintenance selection](../../apps/server/src/memory-repository.ts), [consolidation request preparation](../../apps/server/src/memory-consolidation.ts), [maintenance publication](../../apps/server/src/cognition-maintenance.ts).

## 2. Owners and boundary decisions

The engine owns valid IDs, optional communicative direction, committed occurrences, observer-scoped evidence, ordered retention, reusable Unicode preparation, shared reference/grammar operations, request ownership and publication authority. The installed world owns which bodies produce or detect speech, acoustics, language comprehension, recognition, lexical disclosure, personal significance, animal dispositions and available action meanings. The [bundled speech policy](../worlds/base/speech.md) owns NST's paired half-word choice and fictional partial-quotation wording, selected and pinned through the same installed speech/perception boundary for atomic and streamed speech. It consumes the engine's prepared lexical delta; the [NST mask contract](npc-speech-streaming-tech-design.md#stream-stable-partial-mask) owns exact preparation and continuation. No server, model or client independently chooses listener words.

For the bundled world, a detector capable of linguistic social perception reliably knows whether audible speech was directed at them. Reliable recognition associates supported later face/voice encounters with the same stored individual. These are deliberately simple world policies. They do not make hearing, human languages, face recognition or animal skittishness universal engine laws.

| Responsibility                  | Existing semantic owner and principal callers                                                                              | Required change                                                                                                                                                  |
| ------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Player freeform admission       | HTTP, WorldService, AiDirector; command and expression endpoints                                                           | One server-owned availability decision and exact request/actor binding for ambient speech, directed speech and freeform Act.                                     |
| Native utterance                | Domain kernel, events and response admission                                                                               | One optional intended target, no engagement prerequisite or implicit membership mutation.                                                                        |
| Acoustic contact                | Domain acoustics, perception, receiver candidate selection; installed acoustic/sense definitions                           | Calculate contact independently of memory and language; reuse it for listener evidence and animal sound intake.                                                  |
| Observer experience             | Domain speech, experience and event publication                                                                            | Commit one complete permitted structured record per actual detector, with memory or sensory retention as appropriate.                                            |
| Recognition and labels          | Base knowledge policy, perception associations; server entity references                                                   | Evidence-supported learned individuals and canonical associations, independently of a name or current-body permission.                                           |
| Wording and participant grammar | Language package and domain narration; server/client projections                                                           | One pure rendering path with explicit roles, observer labels and literal quotation spans.                                                                        |
| Source persistence              | Existing records/history/memory repositories                                                                               | Preserve whole source bodies and complete source keys; derived text and indexes never replace evidence.                                                          |
| Decision preparation            | Decision context, response context, recall and knowledge context                                                           | Use full selected permitted experiences; derive self/addressed/overheard meaning before models receive them.                                                     |
| Narrative preparation           | Narrator, narration source/history preparation                                                                             | Supply the same complete selected permitted experience and optional shared prose; preserve existing story selection, audience and privacy.                       |
| Speech context and compaction   | Conversation-context module and memory repository                                                                          | Retain one actor-scoped heard-speech stream without authoritative group membership.                                                                              |
| Long-term consolidation         | Memory-consolidation, cognition-maintenance, domain experience                                                             | Supply complete selected sources and retain revisioned provenance and attributed meaning.                                                                        |
| Autonomous decisions            | Actor work, AiDirector and cognition policy for people; installed native response owner for ordinary animals               | Preserve natural human silence; ordinary animal acoustic reactions require no model calls and use one native movement owner.                                     |
| Presentation                    | Domain event-presentation policy; protocol; publicEvent; WorldComposer, SpeechCaptions, PerceivedEventText and WorldEvents | Reuse installed category/icon/log inclusion and the existing UI routes; add shared permitted speech attribution without restoring the removed player transcript. |
| Recovery                        | WorldService, command/response receipts, save/load and current-format validators                                           | Preserve exact occurrence/job identity, private evidence, external accounting and generation fences.                                                             |

Apply the [boundary procedure](../engine-and-world-boundaries.md#5-a-repeatable-boundary-decision), [identity contract](../identity-and-references.md#contract), [memory contract](../memory-architecture.md#personal-perspective-and-acquisition), and [source-history principle](../engine-and-world-boundaries.md#preserve-precise-history-and-solve-the-general-cause). A selected rule reaches producers, menus, schemas, model instructions, rendering and restoration through its owning definition. No layer copies base-world policy prose or tests species/name strings to choose behavior.

A materially different supported fixture must demonstrate the seam: a body that detects an acoustic event but cannot understand linguistic content, alongside a linguistic listener that hears a familiar unseen speaker. The fixture changes real disclosure/capability behavior rather than merely renaming a human.

## Active combined-assignment implementation plan

The same AI continues on `codex/implement-complete-first-playable` in
`/Users/mzw/.codex/worktrees/214c/OpenLegend`, preserving the supplied Main opening.
Combat supplies the installed personal-danger, busy-choice and native animal
owners. Its independent Ada and measured population-speed failures remain open;
speech must preserve those requirements and recheck affected paths. No phase
checkpoint authorizes merging or ends the combined assignment.

The preimplementation source audit identified duplicate intended-recipient fields,
visual/word address gates, episode-limited identity, membership-based dialogue and
lossy memory adapters. The connected core now addresses those findings; the original
4,000–7,000-line estimate described that cross-layer implementation, not remaining
work. New A/ACS consumers must reuse the installed event, observer knowledge,
records, history, director, composer and animal owners while preserving private
attribution, current-format saves and delayed authority. SPK and the specialist
trackers retain their actual unfinished scope.

The first cut installs a pinned social-perception definition from the existing
knowledge YAML, with human source species, sight/linguistic-voice channels and
reliable detected addressing. Hearing, producing speech and understanding words
are independent: the current actor capability record explicitly includes
`language`. The same build-time generator validates the profile before importing
the initializer that consumes its generated data. This prevents its first run
from constructing a world against stale generated knowledge. No loader, migration
or second identity registry is introduced.

1. **SPK01–SPK02 and applicable SPK10:** make one native addressee and a
   discriminated permitted speech record; derive participant roles/projections
   once; extract acoustic contact without widening memoryless audience yet.
   Install persistent recognition through existing observer knowledge, create it
   only on actual supported face/voice exposure, and preserve separate names and
   current visible-body authority. Update all current callers and validators
   together, including literal quotation and target-unavailable refusal.
2. **SPK03–SPK04:** shared typed speech presentation and complete model experience;
   carry full tagged records through native/SQL retrieval and maintenance.
   Replace summary lineage with typed exact source/revision references and
   native-derived attribution groups/coverage through existing source indexes.
   Optional unavailable summaries cannot replace required originals.
   The current SPK04–SPK05 slice changes about 700–1,200 logic lines in the existing
   context and personal-source owners, then removes membership consumers together.
   It selects indexed actor/order metadata and complete-source sizes before reading
   bodies, budgets structured evidence with its prose, and keeps exact native summary
   attribution. Focused checks cover the demonstrated long-dialogue failure, optional
   compaction failure, actor privacy, changed/forgotten sources and later speech.
   Final query-plan and growing-history qualification remains consolidated in SPK11.

3. **SPK05–SPK06:** remove ordinary membership after actor-scoped chronological
   speech preparation is ready. Preserve provider/World Agent conversations,
   independent commitments and operational IDs. Align optional NPC direction and
   one freeform availability gate, with recorded-result recovery before new
   admission and no remote delivery.
   SPK06 proceeds in two coherent cuts, about 400–800 logic lines in total: first
   nullable native/provider speech direction and shared heard-addressed dispatch
   eligibility, then one application availability owner across player commands,
   interactive/Act submissions, visible controls and exact receipt recovery. Reuse
   the current spending/account owners; no payer, allowance or paid retry is added.
   The common availability query checks the existing complete interactive headroom
   against the account that would own the AI work: an addressed NPC for its reply,
   otherwise the controlled speaker/actor. It creates no reservation or payer change.
   The selected composer queries this owner on meaningful input/configuration changes,
   not per simulation frame or once per visible character; submission rechecks it.
   Exact recorded receipts precede new-operation checks. Native recipient identity
   uses existing recognition or actual sight, never guessed hidden world IDs.
   Focused native/provider-fixture/server checks protect direction, zero-word calls,
   no-talk choices, failed generation after committed speech and duplicate recovery.

4. **SPK07–SPK08:** atomically add sound-only sensory records, expiry, storage and
   shared presentation before including memoryless receivers. Extend the existing
   native controller with authored thresholds, cue/pattern retention and one
   finite refuge leg. Repeat suppression cannot renew safety or consume RNG;
   actual bodily danger retains priority and no sound waking is introduced.
5. **SPK09–SPK11:** align compact Speak/Act drafts, persistent permitted recipients,
   captions/history/accessibility, current-format recovery and all 28 scenario
   boundaries. Recheck speech while busy, unseen recognition, repeated assault,
   one animal hearing/being threatened/hunted, and existing ordinary admission.
   Complete diff review, repairs, documentation and selected static/native/SQL/
   actual browser/live qualification before world-foundation implementation.

Recurring cost grows with actual eligible acoustic receivers, selected personal
sources, retained attribution groups and active animal patterns. Reuse the
existing conservative receiver index and acoustic calculation per occurrence;
select source IDs/encoded sizes before hydration and share complete selected
records within a valid request. Recognition changes invalidate observer knowledge
and reference projections; source/privacy revisions, control/timeline, current
body, acoustic/geometry definitions and native profile pins retain their own
existing invalidation boundaries. No whole-history read or replay occurs per
utterance, browser frame or animal update. Measure detection/recording separately
from human source preparation, provider stages and native refuge/navigation;
retain requested/achieved game progress, queue/command/render waits and memory.

Verification uses the two existing evolving private scenario families and focused
existing checks, not a new permanent test suite. Include positive detected events
before privacy assertions, zero-word unseen calls, visible-only cues, different
listeners/fragments, duplicate labels, SQL cold recall/summary lineage, forgetting
races, exact replay and stale control, sound-pattern expiry and whole/split/restore
continuation. TypeScript, production build/assets and generated-config checks
apply to their changed owners. Native/browser fixtures prove software behavior;
independent human reply selectivity and real-player understanding remain separate
acceptance. Live calls share the existing $10 task ledger and uncertain exposure;
no new phase allowance or automatic paid retry is introduced.

### Next coherent cut — sound-only hearing

SPK07 is estimated at 600–1,000 changed executable lines across the existing
acoustic/perception, event/experience, temporal, record/history, memory projection
and protocol/presentation owners. The principal risks are leaking words or hidden
source identity, admitting sensory records into autobiography, and expiring a cue
needed by active native movement. Add one typed sound projection and explicit
retention to the existing observer record, share direction calculation, then widen
receivers only with validators and all consumers installed. Retain finite absolute
expiry and exclude sensory sources from recall, embeddings, consolidation and
memory editing. Exercise actual emission, projection, native advance, SQL restore
and capability contrasts in the evolving native tool. SPK08 then extends the
existing animal controller with acoustic intake; it does not add another controller.

### Next coherent cut — acoustic reaction in the existing animal owner

SPK08 is estimated at 500–900 changed executable lines in installed native response
profiles, their authored species bindings, the existing animal controller/refuge
selection, sight-episode continuity, current-format validation and exact cue intake.
Add finite acoustic pattern retention and a minimal admitted cue to that owner.
Species thresholds remain authored data; native hearing remains independent of
reaction. Duplicate patterns refresh only their own idle expiry. Extend the same
refuge comparator with heard-bearing preference after actual-danger safeguards,
and require one finite refuge leg before settling when no danger is locatable.
Preserve flight, territorial/body/action priority, physical-life retirement and
saved randomness. Focused checks use actual emission, movement and restoration;
consolidated dense/combined qualification follows stabilized behavior.

### Next coherent cut — compact recipient controls

SPK09 is estimated at 200–400 changed executable lines in the existing composer,
Events details, parent intentions, scoped availability projection and layout.
Keep world selection for visible people and add an explicit Speak-to action to
permitted speech participants in Events. Clearing/switching changes the existing
draft destination, preserving each destination's words and mention independently.
Trust the server's current communication-reference check when a selected body is
unseen; do not copy a hidden body into the view or offer physical actions from that
handle. Current observer-given names may refresh through the existing private
knowledge revision, without inferring hidden appearance or location. Preserve
receipt-first recovery, IME/keyboard guards, scope fences and 500 ms loading feedback.
Move transient feedback into the open composer so it cannot cover the draft.
Verify actual wide/narrow browser selection, clear/restore, unseen voice, unavailable
AI, name refresh, focus and draft behavior. Earlier caption/Events evidence remains
valid unless these changes affect it; human/OS assistive evidence stays distinct.

## 3. Authoritative speech contract

### One event, one intended addressee

Keep the existing WorldEvent identity, occurrence order, simulation time, origin and source-policy pin. For a speech event:

| Field                                        | Selected meaning                                                                                                                                                                                        |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| actorId                                      | Required canonical identity of the speaker. A producer cannot omit it or substitute a display name.                                                                                                     |
| targetId                                     | Optional canonical identity of the single intended addressee. Absence means ambient speech. It does not mean failed delivery, a group member, a responding actor, or the person mentioned in the words. |
| data.text                                    | Exact accepted spoken wording. Delivery and presentation do not rewrite it.                                                                                                                             |
| data.volume and acoustic provenance          | Accepted delivery and the installed acoustic meaning used at occurrence.                                                                                                                                |
| data.utteranceId / existing request identity | Link to the already admitted native request for duplicate suppression and receipt recovery. It is not a semantic reply relationship.                                                                    |
| data.selfIntroduction                        | Existing optional communicated self-name claim, admitted only under the selected naming policy.                                                                                                         |
| audience                                     | Actual observer IDs for which this occurrence produced permitted evidence; not an address list, membership list or guarantee of intelligible words.                                                     |
| origin, at, order and sequence               | Occurrence-time facts used for physical contact, chronology and source identity. They are never recomputed from a later speaker position.                                                               |

The command's optional targetId and the event's optional targetId have the same intended-address meaning. Remove the speech-only command intendedRecipientId and data.intendedRecipientId, rather than keeping aliases or fallbacks. Update command construction, native validation, response binding and every reader together. Neither successful hearing nor the addressee's ability to reply decides whether the event retains its intended target.

A selected addressee must resolve through the requesting actor's permitted address reference and native target-kind validation. A target that has disappeared or become an invalid identity produces an explicit refusal; it never silently becomes ambient speech or another nearby person. A valid extant addressee who is too far away, asleep, unable to hear or unable to speak does not retroactively change the speaker's intention. Receipt and response eligibility are evaluated independently.

Communication references use the recognition/knowledge owner's retained person association, not membership or the current visible-body list. Once legitimately acquired, the selected reference survives loss of sight and audible range while the subject exists and remains permitted in the same observer/world/timeline scope. No new elapsed-time or distance threshold expires it. Actual forgetting/revocation, removal, invalid target kind or changed control/scope can invalidate it. The shared reference projection must retain the selected communication handle even when view.entities no longer contains the body; WorldComposer must not reject an otherwise valid selection solely because that visible-body entry vanished. Other current physical action references keep their own sight, life and geometry requirements. Remembering whom to address never grants delivery to that person.

Self-addressed speech is supported by selecting the speaker's own ID. It remains audible under the selected delivery and has no implied privacy. Ambient speech does not mean private thought.

### Producer and schema changes are inseparable

The field replacement includes:

- Domain Command and ResponseOperation definitions, both native say validation paths, event emission, native availability and any action-intent slot mapping.
- ResponseOperation.talk.addresseeEntityId becomes nullable in the provider-facing schema. Null maps to omission of native targetId; a non-null value must be one of that decision's permitted address references.
- Both local runtime decoders and provider JSON schemas admit the same null/non-null possibilities. Provider partial parsing, final parsing and native admission remain distinct checks.
- entity-references resolves non-null speech targets only; it must not attempt a lookup for ambient speech.
- Player ambient and directed speech both submit the selected optional target, volume and exact text through the same server/native occurrence owner.
- Response receipts and component outcomes continue admitting independently valid speech, thought, note and action components under the existing response contract. An invalid name edit does not discard valid speech.
- Event/history/protocol writers, command fingerprints, source identity extraction, previews, diagnostics and current-format validation use the new meaning.
- Tests and authored examples are updated with the current model. Old-field readers, dual schemas, compatibility adapters and version-suffixed replacement types are excluded by the [development policy](../../AGENTS.md#development-save-policy).

The application may retain a provider conversation identifier for World Agent authoring or a provider transport session. It must not reuse that identifier as an ordinary in-world speech audience, permission or addressee.

### No authoritative semantic reply relationship

Do not add replyTo to an utterance to decide what its words mean. The system records that Mike said “yes” to Ada at a particular time. Recent permitted speech helps Ada infer which question was answered; ambiguity can lead to a clarification. A question-answer guess remains interpretation, not an event fact, commitment, consent or shared decision.

Request IDs, operation-local IDs and triggering source IDs remain necessary technical relationships. They establish which work produced or considered an occurrence, never the authoritative interpretation of “yes,” “I agree,” a promise, or silence.

## 4. Listener evidence and sound detection

### Calculate contact before deciding what an observer can retain

Reuse one source-relative acoustic candidate pass. For each conservative eligible detector, calculate exact contact against the installed sense/acoustic policy. Seeing speech, hearing a sound, understanding words, recognizing its source and storing a long-term memory are different outcomes.

The event owner supplies the complete occurrence before any observer record is copied. The transition commits the actual audience and required compact perspective-perception acquisitions/source support before optional personal-history materialization. A selected target is not inserted into audience merely because it was addressed. A memoryless detector is not removed merely because it lacks the human memory system or a personal `Awareness` row.

The self record uses the speaker's own accepted words and intended address. It is explicitly self-authored experience, not proof that anyone else heard it.

### One permitted source record

Keep the existing Awareness/ExperienceEntry owner for materialized personal history rather than adding another personal history collection. Its permitted speech payload is derived from the frozen acquisition and is the authority for that observer's retained linguistic experience. Native acquisition and compact sensory support precede that optional projection; sound-only animals use the same perspective-perception boundary without requiring a full `Awareness` row. Non-speech native observations continue through their existing payload owner.

For linguistic speech, the selected shape is:

| Location                                                      | Selected meaning and change                                                                                                                                                                                                                                                                                                         |
| ------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Awareness.actorId                                             | Personal-experience owner when this projection is retained. This identifies the perspective, not the utterance speaker, and is not an animal hearing prerequisite.                                                                                                                                                                  |
| Shared permitted participant reference                        | Module A's observer-local exposure, learned individual or evidence-supported canonical association on this same observer record. It is authoritative for the permitted source distinction; a contact or learned local subject never requires a fabricated canonical entity.                                                         |
| Awareness.sourceId                                            | Permitted canonical speaker identity only after supported recognition or a directly observed source association. An unfamiliar first-heard voice alone leaves it absent unless other permitted evidence establishes the source association; an observer-local acoustic episode or tentative belief is not promoted into this field. |
| Awareness.targetId                                            | Authoritative permitted intended-addressee identity when known. For speech addressed to the observer, this is the observer's own ID. An unknown third-party addressee stays unbound.                                                                                                                                                |
| PerceivedSpeech.addressing                                    | For self or heard linguistic experience, required ambient or directed distinction. Directed speech with no known targetId remains “directed to someone else,” not ambient. Seen-only experience stores null because it acquired no addressing fact.                                                                                 |
| PerceivedSpeech.speaker                                       | Saved permitted speaker label/grammar at occurrence, without another independently writable entity ID. Null means attribution was not available.                                                                                                                                                                                    |
| PerceivedSpeech.addressee                                     | Replaces the current recipient field with the saved permitted recipient label/grammar at occurrence, without a second authoritative ID. Null does not erase the directed distinction.                                                                                                                                               |
| Awareness.references                                          | Existing occurrence-time actor/target label references, derived from the same permitted sourceId, targetId and label/grammar facts. They do not grant another identity, name or participant role.                                                                                                                                   |
| PerceivedSpeech.perception                                    | Existing self, heard or seen acquisition. A seen-only cue carries no heard words.                                                                                                                                                                                                                                                   |
| PerceivedSpeech.intelligibility and segments                  | None, partial or clear and the exact admitted heard spans/unintelligible gaps. Unknown words never enter the record.                                                                                                                                                                                                                |
| Delivery, acoustic direction and listener position            | Only the facts the observer is entitled to acquire. An acoustic bearing is not the speaker's exact current position.                                                                                                                                                                                                                |
| Source time/order, importance, urgency and retention metadata | Common source facts used by ordering, scheduling and retention. They do not dictate a response.                                                                                                                                                                                                                                     |

At the refreshed baseline, PerceivedSpeech.recipient already saves an occurrence-time label and duplicated entityId, and its validator matches that ID to Awareness.intendedRecipientId. Replace this field directly with the selected addressee label/grammar. Module A's [permitted participant reference](perspective-perception-tech-design.md) owns source association; sourceId and targetId are canonical projections only where that evidence actually permits the binding. An unbound learned voice retains its source distinction without sourceId; preserve targetId independently whenever the addressee is known. The physical occurrence's actual actorId remains private provenance when it is not known to the observer. Remove PerceivedSpeech.speaker.entityId and Awareness.intendedRecipientId for speech in the same current-format cutover. Update perceiveSpeech, EventEvidence, validateEventEvidence, projectEventEvidence, event copying, persisted history, protocol mirrors and all presentation callers together; retain no recipient alias or fallback reader.

Existing top-level text/content/intelligible/triggerKind/entityIds and references fields used as denormalized speech projections must be derived by one selector from the authoritative roles and payload, rather than independently authored by producers. Canonical actor references map to permitted sourceId and target references to permitted targetId; observer-local references preserve their distinct module-A purpose. Occurrence-time labels come from the same saved participant grammar. A missing canonical source does not erase an acquired local voice distinction, and a local reference never enters entityIds as though it were a world entity. Validate retained projections against those facts and the exact source revision. Non-speech observeEvent reference capture remains with its existing owner. A persisted text/search/index projection is allowed for existing storage access; it is never the only recoverable representation or an alternative writable speech fact.

The same participant selector feeds event projection, response routing, recall and UI. It returns source, intended addressee, self/authored or other relationship, known/unknown direction and permitted labels. No consumer rebuilds the roles from text or falls back to the global event.

### Reliable direction does not fill unheard words

For a hearing detector using the selected linguistic policy, detected directed speech is identified as directed without requiring sight, face orientation, language comprehension of the quotation or a nonempty heard fragment. The event-time role is reliable in this version.

Detection still gates acquisition. If nothing was heard and only visible lip movement was observed, the viewer gets a speaking cue without the guaranteed heard-address relationship. A totally unheard addressed utterance creates no remote inbox entry or cognition opportunity for its intended target.

Represent that boundary as a discriminated PerceivedSpeech shape. A seen-only record has perception: seen, addressing: null, intelligibility: none, segments: [], addressee: null and no speech targetId. It may retain a legitimately visible speaker association. A self or heard linguistic record always has addressing: ambient or directed, even when intelligibility is none and every acoustic fragment is unintelligible. Ambient records have no addressee binding. Heard directed-to-self records bind the observer's own targetId; directed records with an unidentified third-party addressee retain directed with no target identity. Validate these combinations on construction and current-format import. Null denotes an unacquired visual-only fact, not uncertainty about an audibly detected directed utterance.

A bystander can know that audible speech was directed elsewhere while not knowing that addressee's identity. The projection withholds the hidden name, current position and physical action reference. The policy does not upgrade an animal's sound evidence into human language; [animal integration](#10-animal-sound-and-cognition-integration) owns that distinction.

Use this event-time addressee-disclosure table for the selected ordinary linguistic policy. The hearing detector and the speaker are evaluated independently; prior recognition alone does not reveal a hidden third-party recipient.

| Observer and exposure                                                                        | Addressing and permitted target                                                                                                |
| -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Speaker's self-authored record                                                               | Preserve its own selected target, including self-address, independently of delivery.                                           |
| Actual addressee audibly detects speech                                                      | Directed, with the observer's own targetId; no sight or intelligible-word gate.                                                |
| Another listener audibly detects speech and can see the intended recipient at the occurrence | Directed, with that legitimately visible recipient's identity and observer-permitted label. Seeing the speaker is unnecessary. |
| Another listener audibly detects speech but cannot see the intended recipient                | Directed with no target binding, even if that listener knew the recipient earlier.                                             |
| Speech is only seen, or not detected at all                                                  | Seen-only has no addressing fact; an undetected listener receives no record.                                                   |

The projection supplies this mechanical direction cue; it neither edits the literal spoken words nor teaches a name. Do not add a separate model inference, eye-contact test or hidden-entity lookup for it.

### Ordinary spoken danger warnings

SPK01/02 runs A’s [native ordinary-warning adapter](perspective-perception-tech-design.md#native-ordinary-warning-testimony) after the complete actually heard/understood clause has entered the listener’s native evidence. The [world policy](../worlds/base/perception-recognition.md#ordinary-spoken-warning-policy) owns the finite clause grammar, exact unique known-place label and approximate current interval. This ordinary semantic producer uses the existing speech/observation intake and source-owned retained-place capsules. Prepare the complete exact-label index through the existing bounded activation/dirty owner before dependent native mutation; a missing preparation is a hold, not an unknown label. No history SQL or global place lookup occurs inside hearing or a captured cut.

The actual journey is freeform/player/NPC utterance → C’s admitted words for this listener → A’s attributed danger claim with heard-span and original place support → F’s ordinary warning intake. Each step retains the original utterance time and its own actual acquisition; the full claim must be acquired inside the world’s half-open interval. F does not parse text, resolve deictic words or fabricate a current interval. The result remains possible testimony, not verified danger or a newly identified speaker. Partial clauses, unsupported language, ambiguous/unknown places and expired claims supply no native current warning, while preserving all independently acquired speech. Optional playback, restored captions and later recall cannot repeat admission or reset `now`. A bounded doorway fixture must disclose its place extent when acquired; a point-only retained place is never enlarged from hidden current geometry.

## 5. Individual recognition and separate names

The accepted base-world rule separates detection, source distinction, supported person recognition and learned names. Voice recognition depends on familiarity, evidence quality and the selected Perception policy. First hearing of an unfamiliar unseen voice supplies no canonical person association. A voice learned through sufficient personally acquired association can later identify a familiar person without current sight or complete linguistic understanding; weak matching evidence remains tentative or unknown. The [shared contract](stealth-awareness-tech-design.md#shared-contracts) fixes those meanings; the [module-A design](perspective-perception-tech-design.md) supplies detailed matching and familiarity policy. A legitimate retained identity does not expire merely because current sensory exposure ends.

Reuse observer identity/knowledge ownership. An encountered individual can have a recognition association with an empty givenName. Sufficient permitted history may establish a distinguishable observer-local learned individual without a canonical entity binding; it uses the same identity owner, and deliberate subject notes use the same knowledge-document owner. A mere sound does not establish an individual. Naming, writing a subject note and completing a conversation are not prerequisites. Perception episodes remain useful for actual contact, movement and stale current-body bindings, but no longer decide whether a person has forgotten who a known individual is.

Changes through [base knowledge](../../packages/domain/src/worlds/base/knowledge.ts), [entity references](../../apps/server/src/entity-references.ts), [knowledge context](../../apps/server/src/knowledge-context.ts) and [recall](../../apps/server/src/recall.ts) must establish all of the following:

- Personally acquired evidence may establish an observer/subject association with an empty givenName. Seeing a speaker while hearing their voice can supply a cross-sense association; a first unseen unfamiliar voice cannot. Later recognition reuses an association only when the current evidence and installed policy support it. Recognized identity, name, appearance and present location remain independent facts.
- A recognized unnamed person remains individually distinct in raw memory, summaries, optional retrieval and delayed context. Generic species grouping cannot combine two supported distinct individuals merely because neither has a name.
- Preferred names remain observer-owned labels. Duplicate names, aliases, later introductions and renaming do not change the canonical subject or existing relationships.
- A spoken self-introduction remains a communicated claim. The selected policy can learn it from actual eligible heard words and a supported source association; the old visibility-only acceptance must not block a recognized unseen voice.
- Raw player introductions remain ordinary speech available for the listener's existing optional name interpretation. No second paid classifier or fixed English name-pattern parser is introduced.
- A generated selfIntroduction annotation never exposes words outside the listener's heard spans, the speaker's private authoritative name, or another person's name through a quotation.
- Under NST, stable recognition/addressing is fixed at first publication, while introduction learning waits for terminal readiness. Resolve the exact observer/event capsule rather than newest awareness or current sight, and require the complete claimed name in actual permitted contiguous heard words. A completely heard accepted-prefix name may teach after later interruption; a hidden or unfinished name and header-only metadata may not. Apply the native knowledge change once and preserve frozen occurrence labels.
- A known identity does not make every current property knowable. Reference projection still omits hidden position, inventory, body values and private notes.
- A speech-addressable known voice can be referenced for communication without becoming a currently sighted physical action target. Native action prerequisites still require the relevant permitted contact and geometry.
- Historical targets may outlive a current entity. Their saved labels and source identity remain history; new physical commands require a valid current target.
- Explicit forgetting/correction and current privacy overlays continue revoking the relevant recognition/knowledge associations through the existing owner. They are not undone by save/load or a stale source record.

Opaque model handles may remain observer-scoped, but their recognized-person association must no longer depend on the current encounter token. Use the existing complete identity key/encoding and collision handling. Do not build a second identity registry or expose database IDs as display names.

Keep the refreshed entityBodyReference presentation fence separate from this durable person association. Its opaque visible-body reference protects delayed physical choices when physicalLife changes; a stable recognized person ID does not authorize an old body choice or reveal the hidden life count. Ordinary naming or speech recognition does not replace that current-body check.

For the ordinary linguistic-person baseline, an unfamiliar unseen voice remains without a canonical sourceId. The evidence can retain an observer-local distinguishable source or acoustic episode where supported, and a tentative recognition remains an actor-specific inference. Confirmed recognized unnamed people remain distinct across records. Reliable directed-to-self awareness stays a separate selected linguistic rule: knowing that a call addresses me does not identify its speaker. Nonlinguistic animal sound consumes its own permitted source-association policy and gains no human identity knowledge.

Uncertain recognition is part of the shared accepted target. The [observer-specific perception feature specification](perspective-perception-feature-spec.md), [technical design](perspective-perception-tech-design.md) and [implementation tracker](../maintainers/perspective-perception.md) supply SAD-A's concrete acquisition, familiarity, association, correction and retention contract. SPK consumes that owner for speech and introductions; it does not implement another voice registry or probability model. Disguise production and richer communication retain their separate scope.

## 6. Shared presentation and complete model evidence

### Reuse participant grammar instead of rewriting finished prose

Reuse the existing participant grammar in [the language package](../../packages/language/src/index.ts) and [domain narration](../../packages/domain/src/narration.ts), adding only the shared pure presentation operations described below. They receive already-permitted structured facts and an explicit perspective; they cannot query the world, infer access or mutate memory.

The refreshed [domain event-presentation policy](../../packages/domain/src/event-presentation.ts) already owns category, icon and ordinary-log inclusion, with [base-world choices](../../packages/domain/src/worlds/base/event-presentation.ts) supplied through the selected world. Preserve that policy and its existing publicEvent projection in [perceived-events](../../apps/server/src/perceived-events.ts). displayToPlayer selects ordinary UI rows before paging/search; it does not decide whether a detector experienced an occurrence, whether the full permitted source is retained, or whether cognition may select it. Do not introduce a second speech category/icon map or use an omitted ordinary log row to erase semantic evidence.

Extend the existing projectEventEvidence/publicEvent handoff while its EventEvidence is available: derive the disposable speech presentation from that evidence and pass it into PublicEvent.speechPresentation. Keep the permitted source/target fields, occurrence identity and installed presentation metadata on the same PublicEvent. Do not reconstruct missing evidence from finished ActorEvent.text or cast a reduced public event into a full Awareness. [PerceivedEventText](../../apps/client/src/ui/perceived-event-text.tsx), [SpeechCaptions](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/apps/client/src/speech-captions.tsx) and [WorldEvents](../../apps/client/src/ui/world-events.tsx) consume this shared view; they remain the existing UI owners.

The shared renderer handles:

- Subject, object, possessive and reflexive person roles: I, me, my and myself for the owner; permitted third-person labels for other participants.
- Verb agreement and normal sentence casing.
- The difference between “I said to Ada,” “Ada said to me,” “Ada said to Ben; I overheard,” and “someone spoke nearby.”
- Literal quotation spans. First- and second-person words inside a quotation belong to its speaker and intended recipient. No substring replacement changes “I,” “you,” names or ID-looking text inside quoted content.
- Heard, partly heard, seen-only, self-authored, inferred and imagined acquisition. A spoken claim remains a spoken claim.
- Missing identity and partial words without fabricating an exact body, name, addressee or text.
- Compact caption/transcript attribution and full personal evidence wording from the same participant facts.

Natural first-person prose is the default for the memory owner's experience. Do not force awkward third-person “the memory owner” narration as the sole method of avoiding attribution bugs. Summarization instructions receive explicit roles and can use ordinary I/me consistently. A summary used for a different reader must retain its original owner label or be rendered through the appropriate perspective; never reinterpret its first-person prose as the new reader's experience.

No new middle-dot separator is used in captions, directed-speech labels, transcript attribution or related explanatory copy. Use ordinary words, spacing and layout. A compact “to Ada” or accessible equivalent is derived from the same data rather than inserted into the spoken quotation.

### Minimal shared exports and their contracts

These are proposed exports in the named existing owners, not delivered APIs. The read-only return types are disposable projections of one ExperienceEntry; none is an independently editable or persisted fact model.

| Owner                                | Export               | Contract                                                                                                                                                                                                                                     |
| ------------------------------------ | -------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| packages/domain/src/speech.ts        | speechRoles          | Select permitted participant references, acquisition, ambient/directed/no-acquisition meaning and the owner's relationship from the existing EventEvidence shape, also satisfied by Awareness. No world lookup, name lookup or word parsing. |
| packages/domain/src/narration.ts     | renderNarrationParts | Render existing typed Narration parts using an already-permitted name map and explicit first-person identity. Literal strings are appended unchanged.                                                                                        |
| packages/domain/src/speech.ts        | speechPresentation   | Derive one presentation view with typed attribution spans, direction label, exact fragments, personal wording and accessible wording. Captions, Events and memory reading choose fields/layout from that view.                               |
| apps/server/src/perceived-context.ts | experienceForModel   | Project the complete selected ExperienceEntry with permitted entity/source handles and explicit perspective. It removes server authority metadata without reducing the semantic record to prose.                                             |

The minimum signatures are:

```ts
// packages/domain/src/speech.ts
export function speechRoles(evidence: Readonly<EventEvidence>): Readonly<SpeechRoles> | undefined;

export function speechPresentation(
  evidence: Readonly<EventEvidence>,
  perspective: Readonly<NarrationPerspective>,
  purpose: 'personal' | 'caption' | 'neutral',
): Readonly<SpeechPresentation> | undefined;

// packages/domain/src/narration.ts
export function renderNarrationParts(
  narration: Readonly<Narration>,
  perspective: Readonly<NarrationPerspective>,
  grammaticalPerson: 'first' | 'second' | 'third',
): string;

// apps/server/src/perceived-context.ts
export function experienceForModel(
  entry: Readonly<ExperienceEntry>,
  bindings: Readonly<ExperienceModelBindings>,
): Readonly<ModelExperienceEvidence>;
```

SpeechRoles derives participant references from module A's permitted associations on the same evidence and canonical source/target projections where supplied. It preserves an observer-local exposure or learned individual even without a canonical speaker ID. It also contains acquisition, addressing: ambient | directed | null, and relation: self | addressed | overheard | ambient | seen. A self-authored utterance selects self; heard directed speech selects addressed exactly when its target is the owner, otherwise overheard; heard ambient speech selects ambient; visual-only speech selects seen with null addressing. Sound-only and non-speech entries return undefined. EventEvidence is the existing committed observer projection, not a new parallel speech record; a full Awareness can be supplied directly. The caller must never recover absent roles from the global event. This is one selector reused by response routing, trigger wording, recall, model projection and presentation.

NarrationPerspective contains an optional selfId and a read-only map from the existing collision-checked encoding of a permitted participant reference to the Named grammar type. Public occurrence wording and reference links use the source's saved occurrence-time labels; learning a name later does not rewrite what this observer knew at that occurrence. Other explicitly scoped knowledge views may supply their own permitted labels without mutating that source. An unbound source receives only its acquired description or a generic literal label; an observer-local learned voice can retain a permitted local label without a fabricated entity ID. The renderer performs no WorldState read and has no global-name fallback. Its explicit grammaticalPerson argument controls grammar, not whose experience the record contains. Existing renderNarration(world, narration, viewerId) can prepare this context once and delegate to renderNarrationParts so non-speech callers share the same loop. Retain the existing language exports personPhrase, personalPronoun, namePhrase and presentTense; extend the shared personalPronoun role helper with an explicit first/second-person parameter for I/me/my/myself versus you/you/your/yourself where needed. Third person uses the permitted Named binding. Do not add another UI pronoun dictionary or string-replacement layer.

Select that label context once at the surface boundary, using the same shared resolver:

| Surface                                                                 | Label context                                                                                                                                   |
| ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Events, participant-filtered occurrence history and historical evidence | Saved labels known at that occurrence.                                                                                                          |
| Current person display and composer recipient                           | Current observer-permitted labels for the same recognized identity.                                                                             |
| Active speech caption                                                   | Its committed occurrence's permitted labels; later naming never restarts the caption or changes utterance identity.                             |
| Model evidence                                                          | Preserve occurrence-time label facts explicitly; current permitted person handles may also supply a current name without rewriting those facts. |

This selects existing presentation context; it adds no user-facing toggle, alias history or second naming service.

SpeechPresentation contains acquisition, speakerLabel, directionLabel or null, the read-only exact SpeechSegment sequence, personalText, accessibilityText and typed display parts. Each display part is a literal text span, a permitted participant span with the module-A reference kind, reference, role and rendered text, or a quotation span containing the exact SpeechSegment sequence. The shared builder derives these parts and their flattened text together. PerceivedEventText renders speech participant links from those typed spans instead of matching a name in finished prose or locating the quotation with a ': “' substring; its existing non-speech mechanic explanations retain their own owner. Quotation spans never create identity links. Caption queues use only the permitted exposure/participant distinction, with each real utterance retaining its own scoped occurrence source identity; an anonymous caption cannot be joined through a hidden PublicEvent.actorId. A head anchor additionally requires a current-body grant from the existing presentation/visibility owner. Recipient display uses the shared directionLabel instead of its own speech.recipient phrase.

The segment sequence comes directly from the permitted payload; heard text stays literal and gaps stay gaps. A seen-only view has no quotation or direction label. A heard but unintelligible addressed view can still say that someone spoke to me without inventing words. The explicit purpose selects personal I/me wording, compact caption wording that can use you, or neutral permitted-name wording through the shared grammar. It never changes participant identity or quotation content. For personal memory, first person is the evidence owner; a different permitted reader receives that owner attribution rather than silently treating the reader as the experiencer. A caption can use compact attribution fields without changing the underlying roles. The protocol carries this view beside its existing permitted occurrence/reconciliation reference; it does not add hidden spatial anchoring.

ExperienceModelBindings contains a request-local source handle bound externally to the complete source key/revision, the evidence-owner perspective, and the permitted-reference map prepared by the existing entity-reference owner. Ordinary linguistic hearing can have an anonymous contact, a tentative candidate or a supported recognized individual. Preserve those distinct outcomes through the [observer-specific perception design](perspective-perception-tech-design.md): an evidence-source handle identifies the observer's account, not its hidden physical producer, and a contact handle is not an omitted canonical-person field waiting to be repaired. A candidate's remembered-person reference denotes a hypothesis; it grants neither a current source binding nor current-body authority. Only an already acquired, required participant association with a missing prepared binding is an explicit preparation inconsistency. Refuse that incomplete preparation without querying world truth or silently downgrading a known individual to a species label.

ModelExperienceEvidence preserves the existing awareness | memory | summary discriminator and all task-permitted semantic fields of that selected source, including exact speech fragments, acquisition, participant/direction relationships, quantities and units, uncertainty, corrections and derived-summary coverage. Only explicitly typed reference positions are remapped. The projector must not search-and-replace ID-like text inside quotations, personal notes or other literal source strings. Technical generation/receipt/source authority remains in server bindings. The result may include the shared rendered prose for readability, but a consumer receives the structured value as well.

All these functions are deterministic and side-effect free given their inputs. They perform no fetching, embedding, paid inference or recording. The caller owns selection, permission preparation and current-source validation; the source mutation owner owns persistence and derived indexes. Provider JSON construction, attention, final decisions, Narrator preparation, memory consolidation and compaction use experienceForModel instead of inventing separate reduced evidence shapes. Each UI uses speechPresentation rather than a separate directed-speech phrase function.

Model preparation and output publication retain the canonical [shared service instructions](../agent-content-and-companion-safety.md#every-characters-system-instructions) and [delivery safeguards](../agent-content-and-companion-safety.md#safeguards-beyond-the-prompt). Full retained experience means admitted observer evidence, not rejected generated output or privileged service instructions; this project does not duplicate that policy or claim its separate release qualification.

### Structured evidence is primary; prose is a view

Replace the text-only boundary between selected experience and model preparation with a complete tagged ExperienceEntry plus its scoped source identity/revision. Reuse the existing awareness, personal-memory and summary variants. Do not introduce a second writable experience object whose contents can diverge.

A selected evidence item carries its entire actor-permitted source payload: owner/perspective, occurrence identity and time/order, acquisition, known participant roles, exact heard segments, uncertainty, relevant native structured facts, and correction/retention status. A derived summary carries its complete stored summary and source coverage. Private thoughts remain distinguishable from external events.

The server's internal binding retains canonical IDs, record kind, source revision, generation, permissions and execution metadata. The model-facing projection replaces entity IDs with permitted handles and useful role labels. It removes only server-only technical authority, not meaning. It does not remove units, outcomes, direction, partial-hearing gaps or participant relationships to save tokens.

Prose may accompany a structured source where it helps reading, but it is generated by the shared renderer and cannot become the sole evidence supplied to a consumer that needs the record. Do not serialize full unrelated WorldState or use a raw global WorldEvent as a substitute for a missing observer record. The proposed [single-occurrence rendering contract](../technical/situation-aware-cognition-context.md#one-complete-evidence-occurrence) makes this one model-facing account: when a structured payload already contains its readable narrative, role indexes refer to it instead of copying that narrative into another section. All meaningful structured fields remain; the stored-source contract is unchanged. SC03 owns the still-pending prompt cleanup.

Attention, immediate response generation, appraisal, optional knowledge editing, Narrator preparation, conversation compaction and long-term consolidation share these source and presentation primitives. Narrator receives each selected recipient-permitted ExperienceEntry with optional shared prose and local handles instead of awareness text alone; its existing story selection, recipient scope, privacy and publication authority remain unchanged. Each task selects only needed sources through its existing bounded owner. Complete source content does not mean every character receives every past experience in every call.

### Roles in decision preparation

The thinking actor's self reference and a speech source's relationship to that actor are supplied directly. There is no need for a model to infer identity from a display name or compare ungranted database IDs.

An addressed trigger says that the speech was directed to this actor, even if the words were unintelligible. An overheard trigger preserves whether its target was another known person or an unknown third party. An ambient trigger permits response without implying invitation. The current body, concerns, personality, accepted self-understanding and relevant obligations remain separate context sources.

An addressed utterance creates a response opportunity, not a forced verbal reply. Empty operations, continuing work, a supported gesture, a private thought, a refusal or a relevant action remain legitimate. The selected world may favor prompt social attention without a deterministic “always answer” rule or a hidden helpful-assistant instruction.

## 7. Persistence, recall and long-term consolidation

### Full source bodies and exact keys

The existing memory/history repositories persist the entire selected observer record before trimming active residency. Every hot and cold read must return equivalent source meaning.

Change RetrievedMemory and maintenance preparation so the complete tagged ExperienceEntry remains available alongside any derived reading/embedding text. Remove the use of a generic MemoryRecord projection as the authoritative input to consolidation. Native no-database callers use the same structured preparation contract.

The coordinated stored/transport changes are:

| Current field or boundary                                           | Replacement contract                                                                                                                                                                                                                                     |
| ------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RetrievedMemory.memory with optional awareness                      | A required entry containing the existing tagged ExperienceEntry and its exact revision. Ranking score remains optional. Any reading/embedding text is a derived projection, not a second authoritative MemoryRecord.                                     |
| Maintenance sources obtained by selected.map(entry => entry.memory) | The complete selected entries with scoped references, source revisions and preparation coverage. Do not downcast at the maintenance handoff.                                                                                                             |
| Consolidation request text plus small metadata                      | The complete task-permitted source projection and optional shared-renderer prose, with an opaque request-local source handle bound to its complete native key.                                                                                           |
| ExperienceSummary.sourceIds containing untyped IDs                  | A sources collection of typed source-kind, native ID and exact revision references. World and actor come from the owning summary partition; cross-scope transport includes that scope explicitly.                                                        |
| Summary text with source IDs but no structural attribution          | A required native-derived attribution manifest and indexed exact source coverage, projected structurally by every selected-summary consumer as specified below.                                                                                          |
| Summary coverage and invalidation indexes                           | Index those complete scoped references. Direct derivation may reference an earlier summary; leaf provenance is derived through retained permitted lineage, never a separately writable competing source list.                                            |
| Protected-source preparation                                        | Retain the complete original ExperienceEntry in the existing hot/cold source store and its required binding. A retained summary wrapper must resolve that source when full protected evidence is required; a shortened generic sentence is insufficient. |

The source-kind discriminator reuses awareness, memory and summary. The native ID is Awareness.eventId for awareness and the corresponding record's id for the other two kinds. Revision is the existing exact source-content revision used by preparation, not a new schema-version number. The actor/world storage partition is part of identity even when it need not be repeated inside every local reference. External or cross-owner keys include all parts. Update current source edits, corrections/forgetting, dependency indexes, appraisal/commitment required-source selection, editor entry keys, embedding adapters and restoration consumers together; no sourceIds compatibility alias remains on stored summaries.

Use a complete source key: world, actor, record kind and native source/record ID, with the exact source revision. A single occurrence may legitimately support both awareness and a commitment; joining by the event ID alone must not select or modify the wrong record. Preserve structured tuple boundaries with the existing identity encoder rather than concatenating arbitrary IDs with separators.

Source replacement, correction, forgetting, explicit owner edits and generation changes invalidate text projections, embeddings, summary coverage and cached preparation. Derive changed indexes from the existing mutation owner in its commit. No UI or model can update denormalized role/text columns separately.

### Consolidation input and output

For each selected batch:

1. Select eligible records and their sizes in the actor-scoped consistent SQL read.
2. Hydrate the complete original perceived experience for each raw source, or the complete existing derived summary for a summary source. Count full serialized payloads and escaping before dispatch.
3. Prepare permitted participant references and the shared rendering from that record. Pass the structured experience to the summarizer, not only its rendered sentence.
4. Require faithful chronology, who said/did what to whom, literal retained words, acquisition, uncertainty and consequential qualifications. The model may group compatible routine experiences but cannot reinterpret testimony as witnessing or speech as consent.
5. Accept only a covered, revision-current grouping under the existing native consolidation owner. Preserve every protected source separately and faithfully; copying a shortened projection is not preservation.
6. Persist summary text with exact scoped source references and coverage. There is no single speaker/target pair on a multi-utterance summary.
7. Retire active raw recall only through the existing retention operation, retaining the complete source/provenance needed by the applicable history contract and current privacy policy.

An existing summary is honestly identified as derived. Revising it does not authorize reconstructing missing exact words. If a required distinction needs an original source, resolve the permitted original observer record within the same bounded preparation or retain the prior result and report incomplete preparation. Never recover missing words or roles by loading the original global event as if the character perceived all of it.

The summarizer receives source-local handles generated from complete server bindings. It cannot manufacture entity identities, broaden its audience, invent a participant or change another actor's mind. Its refusal, invalid output, oversized output or incomplete coverage leaves prior records intact. No automatic paid repair call is added.

### Structural attribution in every selected summary

The native summary owner derives its single typed source collection from the selected direct references and inherited references already retained by selected child summaries. It deduplicates complete kind/ID/revision keys. This bounded closure preserves source invalidation after a child leaves active residency without a second writable provenance list. The same publication derives attribution coverage and its SQL index; ordinary model reads receive opaque source handles and group facts without hydrating lifetime leaf bodies. Existing 8,192-row/4-MiB preparation limits are shared with native admission, not new forgetting rules.

A summary containing represented speech must carry more than prose and source IDs. Add a required native-derived attribution manifest to ExperienceSummary and to the existing automatic speech-compaction artifact. An empty manifest explicitly means its selected sources contain no speech; absence is not a valid way to bypass attribution. The manifest is a revisioned projection of the observer's source records, never model-authored speaker/addressee truth.

The native experience/consolidation owner derives the manifest from the exact accepted source group. For a raw speech source it uses speechRoles and the permitted PerceivedSpeech fields. For an existing summary it consumes that summary's already validated manifest and indexed coverage, without rehydrating all of its lifetime leaves. The compaction owner uses the same derivation on its admitted source prefix. Model prose remains derived interpretation; its manifest provides independent structured participant evidence.

The stored manifest contains its exact input/coverage digest and read-only attribution groups. Each group has:

| Field                                   | Derived meaning                                                                                                                                                                                                                                                                                                          |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| speakerId and targetId, when bound      | Only the observer-permitted participant identities, never a lookup of the global event.                                                                                                                                                                                                                                  |
| Shared permitted participant references | The same module-A contact, learned-individual and supported canonical distinctions as raw speech; absence of a canonical ID cannot merge two unresolved voices or erase their separate acquired history.                                                                                                                 |
| addressing and observerRelation         | The source's ambient/directed/seen-only distinction and self/addressed/overheard/ambient/seen relation.                                                                                                                                                                                                                  |
| acquisition and intelligibility         | How those speech facts were acquired and whether words were absent, partial or clear.                                                                                                                                                                                                                                    |
| firstAt, lastAt and sourceCount         | The event-time range and number of distinct supported original occurrences in this attribution group. Reusing the same occurrence through several summaries does not increment that count. A later actual retelling is a distinct speech occurrence, but does not become a new firsthand witness of the recounted event. |
| supportKey                              | A deterministic group key bound to the exact scoped original-source coverage in the existing summary-source dependency index. It is not a semantic reply relationship.                                                                                                                                                   |

Coalesce only equivalent participant/acquisition/role tuples. Two recognized unnamed speakers remain different groups. Ordinary unfamiliar voices, tentative identifications and unknown addressees retain their permitted contact/association distinctions; aggregation does not assert that several unidentified sources are one individual or that a candidate is the confirmed speaker. A summary of Ada addressing the owner and the owner addressing Ben therefore retains two structural relationships even when its prose is a single paragraph.

The same native source manifest also preserves module A's independently supported facts, their original timestamps, modality/evidential role, precision and qualified associations. The speech groups add participant/addressing structure without replacing that fact-level coverage or creating a second writable manifest. Their firstAt/lastAt range describes the group's occurrences; it cannot refresh a stale weapon, location or activity fact because a later utterance appears in that group. Consolidation and compaction consume [PP04's fact-preservation contract](../maintainers/perspective-perception.md) alongside these speech-specific roles.

Extend the existing summary-source index with the attribution-group key and exact scoped source kind/ID/revision coverage. This index is generated by the same native commit as the manifest; it is not separately writable social data. Coverage retains each exact immediate input reference alongside child transitive coverage, including retired intermediate summaries, so their correction/forgetting dependencies survive further consolidation. Deduplicate by complete source identity/revision so several derived summaries of the same speech cannot manufacture distinct occurrences. A new retelling has its own utterance identity and heard-claim status; do not merge its event by text similarity or count it as independent firsthand evidence of what it describes. The manifest can group many equivalent turns without serializing every source key into each model prompt. Exact original perceived experiences remain accessible through the support key's actor-scoped, pageable source expansion.

During consolidation, prepare per-input native attribution before dispatch. After the model returns its proposed source group, validate coverage and derive that group's manifest deterministically from the prepared inputs. Persist text, typed sources, manifest and dependency rows atomically. The model cannot substitute its own identities, add a recipient, or select a different observer's evidence. Source grouping does not make a paraphrase's claimed semantics mechanically true; the record still marks it as derived.

When experienceForModel receives a selected summary, it must include the complete manifest alongside the summary text and useful coverage. It projects participants to the same permitted model references as ordinary speech and binds each supportKey to an opaque request-local source handle. This gives the model structural who-to-whom and observer-role evidence immediately; it does not require the model to guess that meaning from entity IDs or prose. The shared summary presentation may describe those groups, but its wording does not replace the manifest.

An attribution group establishes the participant/acquisition relationships of its supported source occurrences; it does not mechanically attach those relationships to every sentence of the summary prose. For example, groups for Ada addressing the owner and Ada addressing Ben do not establish which person received each paraphrased warning. Optional gist retains that ambiguity. No new per-sentence claim graph is selected: model-authored sentence handles would not themselves prove semantic entailment.

Prepare exact supporting experience when the caller already knows it needs a particular utterance, quotation, recipient attribution or source required by a native permission/commitment operation. Resolve that exact source or its attribution group's support through the existing actor-scoped bounded retrieval path before generation, under the normal row, byte, revision, privacy and generation checks. For ordinary dialogue, supply useful exact recent and relevant recalled experiences alongside any admitted summary. The native preparation step does not know every statement a model will later choose to make and must not invent semantic matching from a group key.

A model may use an honestly labeled summary as remembered gist when choosing ordinary speech or behavior. This does not require expanding every source that might influence an action reason. If the supplied evidence does not establish who received a particular statement or its exact words, the model preserves that uncertainty, uses a qualified paraphrase or asks for clarification. Summary text combined with group membership cannot supply missing exact attribution, quotation, consent or native authority. A task whose actual execution contract requires an unavailable original receives the existing required-context failure. Bounded tool-capable recall may request more support under its existing admission, but this project adds no mandatory second generation, automatic paid repair or per-sentence claim graph. Never expand all lifetime leaves or reconstruct observer evidence from WorldEvent. A group-level handle is not proof of an exact quotation that was not supplied.

The complete manifest counts toward stored/prepared payload accounting. Before paid work, bound the selected inputs and their possible native attribution through existing source/compaction allowances; split or defer a consolidation batch if needed without retiring its originals. Exact coverage union/deduplication uses the indexed metadata in bounded maintenance preparation, not a fresh lifetime-leaf scan during each model turn. At recall, a summary whose complete manifest cannot fit remains unselected while smaller relevant sources can be retrieved. There is no silent manifest truncation or text-only summary fallback. A missing or stale optional manifest excludes that optional summary; a required summary/source that cannot be prepared produces the honest required-context failure.

Source correction, forgetting, erasure or a source revision change invalidates every affected manifest and parent coverage through the same dependency index. Rebuild a missing derived manifest only from still-permitted retained source records or validated child manifests, with bounded work; otherwise keep it unavailable. Restore preserves the coherent text/source/manifest cut and rebuildable index, then applies current privacy and generation fences. A remembered source ID alone cannot resurrect a revoked relationship.

### Ordinary recall and embeddings

Generic recall receives the same full source object. It derives source/addressee wording from structured roles before attention or model inclusion. A current heard-speech source, cold speech source and source returned through a protected/required lookup must not have different semantics.

Summaries retain their source coverage and native-derived structural attribution manifest through later recall. A list of untyped referenced entities, typed source IDs alone, or a prompt asking prose to preserve roles is not an adequate replacement for the claim that one person addressed another.

Index source-stable permitted content, not transient location, temporary reference tokens or somebody's private current global name. When semantic embeddings use a textual serialization, derive it from the complete source, including important speaker/addressee/acquisition relationships and exact relevant facts. Preserve existing separation between source persistence, embedding readiness and attention selection.

SQL eligibility, explicit required sources, commitments, corrections and exact actor/subject lookups remain independent of optional similarity ranking. A missing embedding means an unready index, not a missing experience. Optional ranking failure does not discard required speech or a recent physical action result. Revalidation after attention checks source revisions, generation, privacy and any current reference bindings required by the response.

## 8. Speech context without ordinary membership

### Actor-scoped chronological context

Remove authoritative ordinary conversation records, joining, leaving, merging, active-group occupancy and inactivity expiry. Speaking does not enroll the target or nearby listeners in an interaction state. Hiding a panel, changing selected addressee or walking away is not a conversation mutation.

Use the existing actor-scoped memory owner to select relevant speech through the prepared snapshot. Self-authored, addressed, ambient and overheard utterances are all eligible, with their respective relationships; eligibility does not make every retained utterance mandatory input. Full retained records remain accessible through scoped recall and history. A turn does not enumerate or hydrate the actor's lifetime transcript.

Separate required current causes from optional dialogue context. The singular trigger, independently required physical outcomes, commitments, corrections and any other source required by the actual proposed operation retain their existing mandatory path. Ordinary unrelated overheard speech remains optional. An unintelligible addressed trigger still carries its complete directed role through required evidence even though it does not qualify as a linguistic transcript turn.

For automatic dialogue context, select a valid derived actor summary when useful and an exact recent suffix of eligible speech within the remaining request allowance. Select source metadata and complete payload sizes before hydration, using the actor/order/key index and the existing row/byte admission. Stop selection at the request boundary; older sources remain available to bounded topic/subject recall or an explicit source request. The current newest-speech protection remains a storage-retention policy, distinct from these request bounds. A request boundary is not fictional forgetting, a conversation membership, or a claim that unselected evidence was considered.

Keep the exact recent suffix chronologically contiguous within its selected eligible range. Independently recalled older sources are labeled with their actual times and source roles; they do not pretend to be adjacent recent turns. Preserve selection coverage, its ordered boundaries and whether additional eligible history remains. A bounded extra metadata row can establish continuation; do not scan all retained history merely to report an exact omitted count.

The actor's own statements, later committed replies in the same snapshot and retained overheard turns remain distinguishable. A singular triggering event is retained separately from coalesced evidence. A response to that trigger can consider later facts already committed before its snapshot; the context must not end artificially at the triggering utterance.

Keep one existing conversation-context preparation owner, now defined by actor/source scope rather than membership. The display name “conversation” may describe an interface or compacted dialogue; it is not an authoritative group.

### Compaction remains a derived read

Reuse current context-byte, source-row, hydration-byte and paid-compaction admission, including a recent exact suffix and an older derived summary. Current ceilings are 24,000 bytes of automatic dialogue context, at most 6,000 summary bytes within that allowance, 24,000 input bytes per compaction call, at most eight compaction calls, and the shared preparation limits of 8,192 rows and 4 MiB. These are request/work bounds, not an entitlement to fill every allowance or a retention cap. The remaining full decision budget can make the available dialogue allowance smaller.

Source selection precedes hydration. Derive/index linguistic eligibility and payload-size metadata through the existing source mutation owner so the actor-scoped ordered query does not parse every historical payload to find its recent suffix. Replace the history conversation join with actor/source eligibility and exact keys. Qualify the actual query plan; a result LIMIT alone does not prove bounded visited work.

The existing compaction owner reuses a validated summary prefix and processes only admitted newly selected source chunks. It must not rebuild an entire actor history on each new turn, require all retained source bodies to hash a cache key, or pay to recompact unrelated old speech. A complete digest of the selected sources and covered prefix, ordered source boundaries, actor, generation, privacy revision, source revisions and relevant naming/reference revisions replace the former conversationId-based cache identity. Corrections and forgetting invalidate the affected coverage through the retained dependency index; they do not require a global payload scan on each turn.

The cache is replaceable and derived. Its identity does not enroll participants, grant earlier speech, or interpret semantic replies. Later speech invalidates or extends the prepared source window under its actual dependencies. Corrections, forgetting, changed names and restoration prevent stale compaction from reintroducing revoked facts.

Compaction receives complete permitted structured sources under section 6. The output preserves meaningful uncertainty, disagreements, questions, refusals and speaker/addressee roles. Ambiguous “yes” remains ambiguous where context cannot settle it. Source coverage is retained even when filler is condensed.

Do not replace the removed group with a hidden pair registry, fixed “currently talking” state, or authoritative time-gap episode. The request selector uses the existing byte/row/recall allowances; it adds no universal fictional memory duration or fixed social turn limit. Irrelevant unselected history remains stored and retrievable.

Compaction is optional preparation. If an optional prefix is stale, cannot fit, or cannot obtain its existing provider/spending admission, use the complete required sources and whichever valid summary/recent complete sources fit, with accurate coverage. Do not fail an otherwise valid reply merely because an optional history summary is unavailable or the actor once overheard a large amount of speech. Preserve the prior valid cached result unless a correction/privacy change invalidates it; never silently strip an admitted source to text or substitute global event truth.

An actual required-source set that cannot fit still produces the existing explicit context-budget failure before paid work. Likewise, unavailable required generation remains unavailable AI work. The caller must distinguish these cases from an optional-context omission. In particular, it cannot promote every speech source into requiredContext merely because the former conversation builder returned it, or treat optional compaction failure as refusal of the actor's entire decision. No missing context creates consent or permission for an action whose own source prerequisites are unmet. Broader capacity remains a measured limitation in the [memory](../limits/memory.md) and [narration](../limits/narration.md) inventories.

### History and selected-person reading

The existing personal speech/history stream remains ordered and pageable through the perceived Events reader. Retained participant-filtered backend history is a read filter over the viewer's actual evidence, not a private channel or a requirement to restore the removed player conversation panel. It includes correctly scoped utterances involving that individual according to the query's documented filter and never adds earlier unheard dialogue because the viewer later spoke to them.

The participant-history predicate compares the selected permitted reference with the source's permitted speaker or known-addressee reference, evaluated only on retained viewer-owned speech experience. Use the same module-A observer-local exposure, learned-individual and supported canonical variants throughout selection and indexing; sourceId and targetId are their canonical projections only when that binding is permitted. Follow a later association only through its exact eligible source links in the existing association index, retaining the original source reference, event-time label and separately dated association qualification in the result. Never join an unresolved voice through its hidden emitter. Include actually overheard utterances involving the selected participant; exclude mere names in quotations, raw-event-only targets and another observer's evidence. A matching seen-only cue remains labeled seen-only. Learning a name or later seeing a recipient does not retroactively fill a missing target binding. Derive this participant index from the same permitted source facts and supported associations at the existing source mutation owner; local-subject history uses the same actor-scoped history service.

Keep exact source/participant indexing and continuation cursors. Do not scan every person's history to build a people menu. Preserve bottom-following, explicit new-content notification, anchor-preserving older-page loads and current receipt reconciliation.

### Source-bound decision ownership and early text

Replace group/generation checks with the actual request dependencies:

- Exact requesting principal, controlled actor, world/timeline and control generation.
- Exact thinking actor and source event(s) admitted for that decision.
- Source evidence revisions, retained/forgotten status and permitted current actor identity.
- The current native body/capability, action/plan and response-publication conditions actually needed by the proposed output.
- Request identity, paid reservation/receipt and response-component ownership.
- Current listener-specific hearing and attribution for the retained provisional preview; NST instead freezes authoritative hearing at first publication and continues enforcing current access and generation authority separately.

Cancellation stops the owned pending inference or withdraws provisional text; it does not delete already committed speech or end independent physical cooperation. A new unrelated nearby utterance does not automatically invalidate every in-flight job. Significant changes follow existing urgency/reconsideration rules and source dependency checks.

Preserve the retained backend's conservative preview eligibility: a complete, independently valid first speech operation addressed to the requesting player, clear hearing and currently permitted source attribution, with exact request/timeline/control checks. Replace only membership dependence. The refreshed world-first UI retired its provisional preview row; this project does not restore that row or put provisional words in captions or Events. Any future qualified early-display caller must use the same actual hearing/recognition/disclosure flow and applicable service output gate; final committed heard history remains available under the new ordinary recognition rule regardless.

The selected NST caller is authoritative progressive publication, with its own approved-prefix boundary through this same native speech owner. It covers all public producers, retains one fixed audience and event identity, and preserves accepted words on failure. The paragraph above remains the narrower current private-preview contract; its requesting-player, current-sight and withdrawal conditions must not be copied into public streaming. Atomic and streamed speech share NST's selected world policy, canonical preparation and exact input bounds under the [generated record and normalization contract](npc-speech-streaming-tech-design.md#generated-record-contract).

All model/context and meaning-based consumers omit an open utterance, even when another event starts their preparation. Closure supplies one shared-native-order semantic readiness transition, retaining original chronological order and an interrupted-prefix qualification where needed. Existing considered cursors, response work and source indexing consume this transition; they cannot infer completion from first-prefix event sequence. Physical recognition is not repeated per append, and no environmental speaking process or new reaction scheduler is introduced. The [NST technical design](npc-speech-streaming-tech-design.md) owns the executable consumer and schema details.

Any backend provisional text remains scoped to its authorized requesting viewer, non-authoritative and absent from world events, memories and other listeners' inputs. Final admission produces one real utterance. Current input status and committed occurrence reconciliation use request/component/utterance identity, never text matching or membership. Failure or cancellation withdraws pending output and leaves any actual earlier speech intact.

### Membership removal consumer checklist

| Consumer                                                                       | Required replacement or preservation                                                                                                                                                                                    |
| ------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Domain conversations, event emit and final reconciliation                      | Remove ordinary membership state, transitions, automatic engagement, merge notices and inactivity cleanup. Preserve speech and perception.                                                                              |
| WorldState, current-format validation, starting state and record serialization | Remove ordinary conversation payloads and rebuildable indexes together; no legacy conversion/read path.                                                                                                                 |
| Response admission and native action/plan lifecycle                            | Remove membership pins only. Keep exact actor, source, response, work replacement, life and action prerequisites.                                                                                                       |
| WorldService / HTTP chat submission                                            | Admit intended speech and source-bound work; no active group creation, join/leave mutation or silent default-person substitution.                                                                                       |
| AiDirector / ActorWork / persisted job fields                                  | Pin exact actor and source causes. Keep urgency, coalescing, cancellation, receipts and spending; separate World Agent transport/session IDs.                                                                           |
| Decision-context / conversation-context                                        | Bounded actor-scoped selection, complete structured evidence, distinct required/optional paths, selected-source validation and incremental compaction.                                                                  |
| Memory repository preparation/validation                                       | Replace SQL conversation membership joins and validation with exact actor/source eligibility and ordered snapshot coverage.                                                                                             |
| History / narration preparation                                                | Remove merge notices and active-group grouping. Preserve observer-only history, source-linked story work and independently owned narration sessions.                                                                    |
| View / protocol / client                                                       | Remove remaining group gates. Preserve compact WorldComposer drafts/status, captions and Events source labels/reading position; retain participant-scoped backend queries without restoring deleted Talk or preview UI. |
| NpcReplyPreviews                                                               | Replace membership gate with exact source/job validity; retain all actual scope, hearing, attribution and final-publication checks.                                                                                     |
| Commitments and physical cooperation                                           | Keep their independently owned source evidence, people, consent and active-work meaning. Speech or panel closure cannot create, fulfill or revoke them.                                                                 |
| Saves, imports, recovery and source editors                                    | Validate the current replacement shape across hot/cold records; preserve identity, privacy and source ordering after restoration.                                                                                       |

Implementation must search actual current references before removal and include secondary debug/history/cursor consumers, not merely the modules listed here. Removal is complete only when no ordinary rule still treats group membership as evidence of hearing, reply ownership or physical consent.

## 9. Player availability and presentation integration

### One freeform interaction availability decision

A server-owned query reports whether the authenticated controlled character can currently submit player ambient speech, directed speech or freeform Act. It composes current authority/participation, pause/operational holds, relevant native actor capability and configured AI/spending availability through existing owners.

All three user entry points use the same AI-availability condition. This includes contextual menu actions, the compact WorldComposer text bar, selected-person Speak, keyboard submission, direct HTTP/native-command wrappers and any convenience shortcut. Disabling a React button alone is insufficient. This accepted change replaces the refreshed baseline's native Speak fallback when a reply cannot be funded or configured; it does not restore the removed player conversation panel.

The gate is application admission, not a claim that vocal cords physically require an LLM. Trusted native speech already admitted as part of an existing valid operation still follows its own completion rules. Existing deterministic movement, inventory and physical actions are not newly disabled merely because they use another menu.

Known configuration/allowance failure produces a clear unavailable state and retains drafts. Do not purchase health checks or a generated explanation simply to decide whether the button is enabled. The existing route/admission owner remains authoritative after waits. If a provider later fails after player speech was committed, preserve the actual utterance and report unavailable AI work without manufacturing a character reply or replaying the player's words.

A recovered identical request checks its receipt before new-operation availability. A reply to an old request can report its already committed speech under current disclosure authority even when new speech is now disabled. An uncertain send retains its exact identity until reconciled; it is not automatically resubmitted.

Remove the old intelligible-words prerequisites at both actual dispatch boundaries: AiDirector.submit's targetHeard selection and decideAttempt's chat-evidence guard. Reuse speechRoles on the target's complete heard experience so an audibly detected direct call with intelligibility: none can reach the ordinary decision path and produce clarification or silence. A seen-only cue or undetected utterance does not qualify. The native say paths must also stop requiring the intended recipient to possess memory, speech or effective hearing; those are receipt/response properties, not requirements for recording the speaker's intention. Remove response admission's not-heard-to-intendedRecipientId fallback with the duplicate field, rather than preserving it under a new name. Exercise initial submission, recovered receipt and delayed decision admission, not only perceiveSpeech in isolation.

### UI data and interaction contract

Protocol speech DTOs expose the viewer-permitted speaker, optional known addressee, explicit ambient/directed meaning, exact heard fragments and source occurrence identity. They do not expose the raw audience, unknown target name, hidden position or another character's private evidence.

The actual entry owner is [WorldComposer](../../apps/client/src/ui/world-composer.tsx), reached from the existing world/menu intentions. Preserve its explicit Speak/Act modes, horizontal volume control, removable item mention, private draft ownership and exact request recovery. The removed composer.tsx, use-composer-draft.ts, use-chat-history.ts and use-reply-preview.ts are not implementation owners. Shared owner-authoring Conversation components retain their separate role.

The shared source presentation feeds overhead captions and the perceived Events reader through the section 6 owners. Directed speech remains visually located at the speaker where the speaker is visible, with a quiet “to [permitted label]” treatment outside the spoken text. Unknown identities use useful generic wording. For unseen sources, preserve the existing heard-direction or neutral caption/history route rather than anchoring a bubble to hidden coordinates. Preserve Events category/filter inclusion, historical reading position, explicit newest-content navigation and source inspection without adding provider-status rows to that occurrence history.

Changing destination does not rewrite or move an already sent utterance. Draft keys include owner, world/timeline, mode and selected target; ambient speech has its own key. Keep the existing exact-draft-revision clearing, same-send recovery, IME behavior, accessible labels, focus isolation and reading position.

A successful send clears only its submitted draft revision, retaining the selected recipient for later speech. Changing or clearing that recipient switches to the destination's own draft, including the separate ambient draft; it never transfers unsent text or silently submits it. Current recipient labels use the shared current-person naming context from section 6.

NPCs and players use the same optional addressee concept. Ambient NPC speech must remain available in schemas and final native admission, even if a particular response is likely to address the person who spoke.

## 10. Animal sound and cognition integration

**Ordinary animals use native control, with no model cognition.** Hearing remains independent of cognition; people keep their separately designed AI decisions. The [bundled acoustic policy](../worlds/base/animal-sound-responses.md) owns exact profile bindings, values, repetition rules, directional preference and deferred repertoire.

### Existing owners and integration dependency

At pinned main, [base bodies](../../packages/domain/src/worlds/base/bodies.ts) already have native control with cognition, memory, innerWorld and speech disabled. [Receiver selection](../../packages/domain/src/perception.ts) and [speech evidence](../../packages/domain/src/speech.ts) nevertheless require memory. Remove those acoustic eligibility assumptions; do not enable human capabilities to get an animal into the audience.

The selected [native animal design](combat-and-threat-responses-tech-design.md#native-animal-execution-ctr03ctr04) has an installed controller from the combat phase; acoustic intake extends that same owner. Its CTR03–CTR04 controller owns the complete perceived danger set, reachable refuges, continuous-safe settling, species speeds and one movement/flight continuation. Its original generic-noise exclusion is narrowed by this acoustic design. SPK08 retains the installed native seam and speech intake while requiring joint qualification and the new A/ACS extension; it does not require or authorize unrelated PvP/appraisal implementation.

The new A-acquisition/classification, general physical-sound and curiosity extensions consume that installed controller and its saved profile/life/episode/danger owners. Their pending implementation and joint qualification do not replace the recorded speech-alarm foundation.

| Owner                                                            | Required change                                                                                                                                              |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Domain acoustics/perception                                      | Select every eligible hearing receiver independently of memory and language; reuse one listener-local contact.                                               |
| Speech/events/perspective acquisition                            | Retain exact compact native acquisition/source support; derive optional personal sound/linguistic evidence without an animal-specific copy of the utterance. |
| Installed native response profile and body/spawn consumers       | Extend the one selected profile with its acoustic reaction policy; preserve native control and disabled cognitive capabilities.                              |
| Existing native animal controller                                | Consume a new qualifying cue once; update the existing pattern map/alarm and delegate actual movement to its current owner.                                  |
| Navigation, flight, territorial, body/status and temporal owners | Preserve the native animal design's actual safety, interruption, pending preparation, motion and settling semantics.                                         |
| Record/public projection/current-format owners                   | Support sensory-only speech exposure, independent expiry, permitted generic presentation and coherent restore.                                               |

Ordinary animal reactions require no ActorWork/AiDirector admission, provider queue, mind construction or paid opportunity/considered revision. The one native controller supplies continuation, escape, alert settling and blocked behavior without a separate sound-specific command or action payload.

### Sound-only evidence and current-format validation

Derive generic acoustic emission from the committed utterance's resolved source/volume definition and event-time origin. Speech is the first production emitter and remains an instantaneous occurrence; caption reading time supplies no acoustic duration. The [general acoustic source contract](acoustic-stealth-tech-design.md) owns physical source/group proof, real half-open intervals, complete simultaneous-source mixing and measurement boundaries. A native non-speech fixture proves the same typed contact contract accepts sound without words. ACS selects supported contacts, impacts, work and persistent physical sources as implementation stages through this owner; this speech slice remains independently scoped.

Use one compact native perspective-perception result for each actual observer acquisition, with exact source support under the existing observation/experience lineage. Optional personal `Awareness`/`ExperienceEntry` materialization derives from that frozen result; it is not a native hearing prerequisite. The typed `sound` facets carry actual received level and detection/clarity margin, original occurrence/measurement/acquisition times, observer frame, acquired descriptors/classification, quality-dependent bearing/elevation uncertainty or null, and any genuinely acquired visible-source association. The owning lineage keeps required physical-source proof private. Exact occurrence, observer, policy and physical-life references follow the shared acquisition contract. Self-emission is distinguished by that body's actual emitter/acquisition relationship, not historical authorship of an unrelated detached effect.

A linguistic listener can acquire both sound and speech from the same occurrence and retain them in the same permitted personal projection. An ordinary nonlinguistic animal acquires sound without speech: no quoted words, fragments, intended recipient, proper human name, hidden source ID/coordinates, emitted-volume classification inferred from intensity or inferred distance. A later visible source does not retroactively upgrade the acoustic record.

**Explicit validator change:** current `speech.ts` validation and `projectEventEvidence` require a speech payload whenever the source event type is speech. Replace that assumption with validation of the acquired representation: a speech occurrence may produce a valid linguistic projection or valid sound-only evidence. Sound-only evidence must have its admitted acoustic payload and must lack linguistic addressing/quotation fields. Keep required current source/observer/retention fields. Do not manufacture an empty linguistic transcript to satisfy the old discriminator.

Apply this distinction through evidence construction, SQL serialization/hydration, public event projection, shared rendering and current-format save/load. `speechRoles` and `speechPresentation` return no linguistic result for sound-only evidence; the shared generic sound renderer supplies supported intensity/direction wording. World `eventType = speech` must never cause a raw transcript/target fetch. Speech context, source selection and consolidation filters test actual permitted linguistic evidence rather than the world event type alone.

The coordinated [NST contract](npc-speech-streaming-tech-design.md#public-shape-and-patch-semantics) places public `speechPublication` lifecycle/revision on the common event projection, outside optional linguistic `speech`. Sound-only speech-origin evidence receives that same open/terminal lifecycle with its actual acoustic body; it gains no quotation or addressee. The fixed permitted acoustic cue is consumed once at the first durable begin through this section's synchronous native owner; append, close and recovery never repeat intake. Common lifecycle/readiness governs publication and terminal word-derived eligibility without delaying acoustic intake. Atomic speech begins and closes within its one admission transaction.

The same restriction applies to `Awareness.references`, `eventData` and all presentation helpers. A permitted visible-source association supplies its generic observed description through the shared projection, without human names or a hidden acoustic source. This is a disclosure contract, not a UI omission over an otherwise leaked payload.

Retain distinct sensory rows for the authored lifetime and save their absolute expiries. The separate native pattern idle window, open-publication references and terminal closure do not extend old rows or recreate expired evidence. Memory-only recall, embeddings, consolidation, inner-world maintenance and autobiographical editing exclude sensory rows. The native controller receives the committed permitted cue synchronously through the domain transition; it does not hydrate a human mind or wait for a model/storage callback.

**Selected A-acquisition extension; runtime pending.** Retain each actual acquired exposure's compact native record for the authored sensory lifetime and save its absolute expiry. Exact occurrence keys, times, admitted quality and cut membership survive lossless storage sharing under the existing source owner; a full narrative or `Awareness` row per contact is unnecessary. An ongoing heard interval uses one A lease with actual meaningful confirmations, not a new exposure or weak-cue credit on every evaluation. The separate native pattern idle window does not extend old records. Memory-only recall, embeddings, consolidation, inner-world maintenance and autobiographical editing exclude these native sensory records. The native controller receives the permitted A-acquired cue synchronously at the domain decision boundary before optional personal-history insertion; it does not hydrate a human mind or wait for a model/SQL callback.

There is no new acquired-utterance or audible-listener cap. Required recording participates in the same complete native operation admission/commit as section 11. Incomplete recording refuses/holds the operation before a partial audience is presented as complete. An active native episode retains its minimal admitted cue independently of optional raw sensory expiry.

### Shared direction and policy execution

The existing `speech.ts` eight-sector direction projection and fixed two-metre above/below test are the current [HR05 baseline](../limits/hearing-and-speech.md#hr05--localization-and-association), not the selected future precision rule. The [physical-sound policy](../worlds/base/physical-sound.md) and [general acoustic technical design](acoustic-stealth-tech-design.md) select one shared quality-dependent bearing, angular uncertainty and elevation projection for speech and generic sound, with barrier degradation and explicit unknown results. Use those A-acquired facets for animals as well; do not copy the old formula into a second helper or silently narrow uncertainty. Listener/camera rotation changes no saved observer-frame evidence, and null direction never provides a localized source or inferred away vector. Existing historical bearings and current-runtime evidence retain their original meanings until coordinated implementation.

The [world policy](../worlds/base/animal-sound-responses.md#repeated-sound-without-repeated-behavior-work) owns exact intensity bands, self/eligibility exclusion before pattern retention, canonical signature keys, idle expiry and once-per-new-pattern alarm intake. Select its unchanged voice-response bands only from an A-acquired voice-like classification or supported understood-speech facts; ordinary language-disabled animals require the classification. Masked or unclassified utterances use the general received-sound filter. Private occurrence type and unheard words cannot select the voice rule. Apply strong-cue bands or the acquired-weak-cue bookkeeping exception exactly as that policy specifies; weak acquisition does not manufacture stronger reception.

Keep repeat patterns and the general acoustic design’s observed-envelope presence/change baselines under the existing native response owner, separately from A’s accumulation and interval leases. Each canonical pattern key has independent optional `alarm { latestCue, idleExpiry }` and `curiosity { latestCue, idleExpiry }` slots. C/SPK reads and refreshes only alarm; E reads and refreshes only curiosity. Evaluate alarm eligibility first even when an existing alarm slot suppresses repeat work; E’s selected curiosity can run only when alarm eligibility fails. Prune each expired slot independently and remove a key only when both are absent. E’s consumed curiosity-onset receipt stays in C’s existing per-ExposureRef presence/acquisition state, without another map. Settle the complete physical source cohort and required acquisition before response eligibility; coalesce route review through the shared phase owner while preserving distinct consequential occurrences, original acquisition order and exact cut membership. Confirmation, repeats, restore or display reads cannot invent onset. There is no animal paid-work watermark or human new-speech wake route.

A new qualifying cue updates the one alarm and its meaningful review generation. Current body/flight/territorial authority can defer movement without discarding actually acquired evidence. Repeated patterns refresh only their native idle entry, not safe time, route ownership or RNG. New actual attack evidence remains independently effective.

### One physical continuation and no invented acoustic location

Consume the same native alarm state specified by CTR03–CTR04: exact profile/life and causes, phase, permitted danger estimates, selected refuge, pending proposal generation, exact movement reference and absolute review/settling deadlines. All new acoustic state is an extension of this owner, not a separately saved path/action. Current validators must retain its bidirectional movement ownership checks.

Visible qualifying source bodies join the ordinary complete danger set. An unseen sound supplies only a permitted bearing preference or null; it never becomes a fabricated danger point or hidden source binding. The world policy's narrow away-progress tie rank extends the one existing refuge comparator after all actual-danger safety priorities. Rotating evenly spaced candidate bearings alone is insufficient. Current route continuity, weighted saved RNG and preparation invalidation remain in the same native owner.

Null bearing permits a real supported candidate selected from existing heading/order without claiming source localization. With no locatable danger, a newly started escape still chooses one finite local refuge leg before settling. Known dangers, actual geometry and flight coverage can constrain or block it. Reaching an unsafe refuge produces another shared escape leg. Do not replace the shared continuous-safe stopping rule with the former fixed sound-flight lifetime.

Pending route preparation binds current world/timeline, body life, native profile/episode/proposal generation, actual origin/support, movement owner and physical geometry through the existing native design. Revalidate after preparation; stale callbacks cannot consume randomness or replace movement. Re-evaluate the complete currently permitted danger set before committing. A speech source's hidden movement, rename or disappearance grants no extra observations.

### Availability, lifecycle and restoration

Native acquisition and response require no provider availability or spending. The section 9 product gate still disables new player freeform Speak/Speak-to/Act when AI is unavailable; already committed sound, native emitters and existing animal movement remain effective.

An alive sensing body can hear while busy, moving, perched or airborne. Death or a capability/status that blocks perception prevents fresh conscious acoustic evidence. Sound adds no waking or damage rule. Actual bodily contact, rest interruption, incapacity and falling retain their existing owners; an acoustic callback cannot bypass them.

Save compact sensory support/absolute expiries, A acquisition receipts and interval continuation where applicable, native pattern/presence entries, exact profile/life, active permitted cue and the existing alarm/refuge/proposal/movement relationships coherently. Source/group/interval persistence follows the general acoustic owner in the same save cut. Restore rebuilds derived acoustic/navigation indexes without replaying onset, resetting safe time, drawing again or replaying events. Retired sources may remain historical causes; new body lives and removed controller/profile authority do not revive old control. Optional sensory expiry neither erases an active episode's necessary continuation facts nor creates animal autobiography.

Current-format validators check actual required acoustic values, direction domains, retention/expiry relationships, forbidden linguistic payload absence, complete installed profile fields and native episode/life/movement ownership. Reuse the existing saved-format validation boundary; introduce no compatibility aliases or second restore interpretation.

### Precision and behavioral qualification

SPK07 must verify memory/cognition/speech-disabled acquisition without mandatory personal `Awareness`; no detection without a hearing sense; compact sound-only speech evidence through actual validation/storage/public projection; shared quality-dependent direction/uncertainty/null and exact strong/weak band boundaries; record lifetime and interval continuation; permitted visible/anonymous source privacy; and complete dense audience recording.

SPK08 must verify evidence-qualified voice versus indistinct/masked-utterance dispatch, contrasting native thresholds, identical outcomes for different private event types/unheard words/addressees with identical acquired facts, A/B/A/B and new-band/expiry behavior, own-body sound exclusion, genuine away preference subordinate to second-human safety, uncertain/null bearing, complete cohort and sound/attack ordering, active movement/flight/territorial priority, blocked routes, continuous-safe settling and mid-episode restore without new RNG.

Animal fixtures can prove native policy and execution behavior directly. Their CPU/memory cost and player-observed realism still require actual running-game evidence. Animal acceptance requires zero model calls; spontaneous human NPC judgment retains its separate live-model evidence requirement. The [hearing limits](../limits/hearing-and-speech.md#ssp-h02--sound-reactions-without-autobiographical-memory) and [world policy](../worlds/base/animal-sound-responses.md#qualification-and-expansion) retain the deliberate restrictions and expansion triggers.

## 11. Authority, lifecycle and current-format restoration

Use the existing serialized WorldService mutation owner. Validate untrusted command and provider shapes at their respective boundaries, then recheck current mechanical/permission conditions at native admission. A model proposal, remembered ID, preview, shared acoustic candidate or selected target grants no effects or private disclosure.

Speech commitment and the detector records needed to explain its audience are atomic. If required recording cannot be admitted or committed, the operation fails before a partial authoritative utterance is presented as complete. Ordinary persistence failure follows the existing hold/recovery policy rather than allowing lost evidence or half-populated audiences.

Accepted speech is immutable historical evidence of the words already said. NST permits only a trusted append to an open occurrence's body and corresponding observer accounts; its identity, first-publication hearing facts and existing prefix remain fixed, and its terminal body is immutable. Changing a name, moving the speaker, losing sight, changing a draft or canceling generation does not rewrite it. Explicit authorized correction/forgetting preserves the existing distinct source and privacy semantics.

For an already captured NST listener, later sleep, incapacity, death, sense loss, ordinary departure or body replacement does not reacquire or remask the occurrence. Amend the exact retained observer account with its original acquisition facts; current learning/response eligibility, retirement/removal, source suppression and disclosure remain separate checks. Begin's native acoustic consequences validate against the pre-effect admission snapshot. Later publication keeps the original captured producer/source proofs: a genuinely changed dependency can stop the suffix, while receiver changes outside those dependencies do not. The [NST validity contract](npc-speech-streaming-tech-design.md#validity-pause-and-terminal-coordination) forbids refreshing the whole proof to excuse a change caused by that onset.

Keep recognition/name knowledge, full perceived source bodies, summaries and lineage, sensory retained evidence where applicable, prepared native work and cognition ownership in one coherent save cut. Restore does not rerun hearing, learn introductions again, regenerate summaries, replay speech, consume new randomness or restart uncertain paid work.

For NST, capture includes exact accepted open bodies, frozen observer/mask state, operation progress, semantic readiness and native acoustic consequences committed at begin through these same owners. Restoration closes captured open prefixes as interrupted under current privacy authority and persists that first terminal transition before publication; it may finalize their first eligible word-derived consequences but does not replay native acoustic intake or a previously terminal introduction or response. Operational spending remains non-rewindable. The [save/load target](../save-and-load.md#progressive-public-speech--accepted-target) and NST design own this precise boundary.

Current-format validation checks:

- Required speaker and exact optional target references for the source's supported lifetime.
- Permitted speech roles and ambient/directed consistency; self uses the actual source/owner IDs. Seen-only records require null addressing and no addressee/quotation, while self/heard linguistic records require the acquired ambient/directed distinction.
- Sound-only records contain no forbidden speech payload.
- Heard segment/intelligibility/acquisition combinations and finite authored acoustic quantities.
- Complete source key/revision ownership, summary source coverage and the required derived attribution manifest for every represented speech summary.
- Compact native sensory expiry and optional personal-retention eligibility, preserving exact support still required by a cue, episode or evidence cut.
- Any retained native animal response state and its actual body/action owner.
- Absence of obsolete ordinary membership and duplicate recipient fields.

Historical references may lawfully outlive active entities. Validate them against the owning retained history contract rather than requiring every past subject to remain physically active forever. Current commands still need their supported current references.

The changed model follows the [current-format and development policy](../save-and-load.md#current-format-validation). There are no migrations, previous-shape aliases, schema-version suffixes, compatibility fixtures or old-reader fallback. If implementation changes make development saves incompatible, use the existing authorized replacement process with the union of useful starting-world content and report the lost development progress.

Restore increments the external authority generation, cancels/withdraws abandoned pending publication, reapplies current erasure/grant restrictions and issues fresh baselines. Restored IDs matching an earlier job do not revive its authority. Paid receipts and uncertainty remain outside gameplay rewind.

## 12. Performance and bounded preparation

This project changes repeated native recipient handling, history selection, model payload size and autonomous work. It must be measured through complete callers; a short prompt or an indexed first query alone does not establish economical execution.

### Four design answers

| Required question                       | Selected answer                                                                                                                                                                                                                                                                                                                                                                |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| What makes cost grow?                   | Audible/visible detector density per utterance; utterance rate; actor-owned retained source count/bytes; attribution groups and exact dependency coverage; source and name revisions; active sensory records; simultaneous eligible decisions; complete shared-source and observer projections; transcript rows mounted by each viewer.                                        |
| What preparation is shared?             | One source word segmentation and acoustic policy lookup per utterance; conservative receiver candidate selection; immutable source facts across detectors; request-scoped actor/source hydration and participant-label/reference maps; the existing derived actor speech compaction; unchanged installed body/action definitions.                                              |
| What invalidates reuse?                 | Source/observer movement and sensing revisions for new contact, installed acoustics/language/recognition changes, source edits and privacy revocation, actor life/participation, name/reference revisions, new selected speech, current work changes, request/control/generation changes and applicable simulation-time expiry.                                                |
| How is the complete operation measured? | End-to-end send admission → candidate/contact evaluation → evidence/receipt commit → hot/cold preparation → attention/generation/consolidation → final native publication → permitted browser update; count visited candidates, SQL rows/buffers/statements, hydrated/serialized bytes, provider calls/tokens/charges, queue delay, CPU/heap/RSS and visible response latency. |

### Native and storage work

Preserve conservative acoustic candidate coverage and exact listener-local evaluation. Do not cap actual audible recipients to reduce cost. Bound admitted work through existing operation accounting/backpressure, reuse source preparation, and record a refused/incomplete operation honestly. No hidden “nearest listeners only” rule is introduced.

Do not scan all entities to allocate every visible handle or reconstruct recognition on each rendered row. Use the currently needed IDs and the existing exact lookup/index owners. Persistent individual recognition is one observer/subject association; names do not add a second unbounded alias history.

Select source IDs and payload sizes in SQL before hydrating full objects. Use the existing read-only snapshot/read lane, actor/world/generation predicates and indexed source/order/participant lookup. Verify the actual PostgreSQL query plan including loops, visited rows and buffers. A result LIMIT and the current statement timeout do not bound all search work or reader-queue delay.

Count full structured input and its serialized escaping against existing preparation/model limits. Where oversize is provable, refuse before repeated copying. A source that does not fit cannot be silently stripped to its text. Repeated sources shared by explicit cause, recall, transcript and summary preparation are hydrated once per compatible request snapshot and included once with useful role labels.

Preserve current separate admission for mandatory evidence, optional retrieval, model context, recent exact speech, compaction calls and storage. The project does not silently raise their numerical ceilings. It also does not claim a bound on lifetime character knowledge, total archive bytes, every optional similarity scan or a dense burst's total detectors; those growth risks remain in the owning inventories.

### Workloads and unmeasured acceptance

Qualify a small ordinary scene first: player, two independent people, an animal, a visible source and an occluded source. Then vary one growth dimension at a time through the real caller:

- More detectors in a concentrated acoustic area, separately from more distant inert entities.
- Repeated ambient speech and several addressed speakers, including many utterances reaching one observer.
- Cold SQL history with source bodies outside residency, followed by warm repeated reads.
- Much larger unrelated retained speech history with the same immediate stimulus; automatic source hydration and paid compaction must not grow into a lifetime replay or block the same otherwise-valid decision.
- Long personally heard speech requiring compaction, including corrections and unknown-name participants.
- A retained body/identity or acoustic-policy change that invalidates a previously warm read.
- Multiple queued human decision opportunities alongside native animal acoustic reactions and a temporarily unavailable provider; verify zero animal model calls.
- Save/restore, expired sensory evidence and stale completion while a source-bound job is in flight.
- Dense captions with long names, partial hearing, enlarged text and a narrow viewport.

Measure matched baseline and changed versions with the same declared world, configuration, host and offered simulation speed. Native throughput, server preparation and browser responsiveness are separate findings. No numerical capacity or latency success is asserted here; SPK11 records actual measurements and unresolved capacity before claiming delivery.

Avoid paying once for every detector/event. Ordinary animal detection, response selection and continuation use native work only. For people, meaningful change creates an opportunity; common scheduling coalesces related pending causes within its existing allowance, preserves required physical evidence and does not force a written thought. Full paid cost includes routing, optional attention, generation, compaction, consolidation and uncertain dispatched work.

## 13. Integration sequence and required evidence

The dependency order below defines coherent integration cuts. The tracker owns tasks, checkbox state and completion criteria. The feature specification owns the observable [SP-A01–SP-A28 acceptance scenarios](speech-and-social-perception-feature-spec.md#acceptance-scenarios); the evidence below identifies which technical layers must support them.

For coordinated shared streaming, [NST's dependency order](../maintainers/npc-speech-streaming.md#dependency-order) requires SPK01–SPK06 and the relevant SPK09/SPK10 shared presentation, authority and persistence contracts. Those changes may ship in the same coherent implementation cut as NST. SPK07–SPK08 animal controllers, optional media and completion of all broader SPK11 qualification are not hidden prerequisites. No runtime task is completed by this design reconciliation.

1. **SPK01–SPK04: evidence, world policy, shared presentation and durable memory.** Establish one field meaning and full source transport before adapting model prose. Qualify self, directed, ambient, unheard, unintelligible, unnamed and cold/consolidated records through actual producers and readers.
2. **SPK05 and SPK10: source-owned dialogue and restoration.** Replace every membership-dependent consumer while preserving compaction, exact actor/source ownership, history, provisional disclosure and independent physical cooperation. Remove obsolete state only with current serializers/validators/callers updated together.
3. **SPK06 and SPK09: usable player interaction.** Apply uniform freeform AI gating and ordinary optional-address UI through actual menus, composers, shortcuts and HTTP paths. Preserve drafts, explicit send, receipt recovery and accessible direction cues.
4. **SPK07–SPK08: animal detection and native reactions.** Feed the same acoustic contact into compact native A acquisition and the evidence-qualified native acoustic policy before optional personal projection. Extend and jointly qualify the relevant existing CTR03–CTR04 controller and movement seams; no ordinary animal model work or competing escape owner is selected. ACS owns selected physical emitters, group/interval mixing and shared received precision.
5. **SPK11: whole-flow qualification.** Run the affected integrated cases, delayed memory/identity consequences, privacy/recovery failures and meaningful workload measurements. Fix in-scope failures before declaring completion.

### Evidence that must distinguish wiring from behavior

| Layer                      | Required demonstration                                                                                                                                                                                                                                                                                                    |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Source and native evidence | A real utterance occurred; the source retained exact intention/words, each actual detector received only its allowed facts, and the full required audience/evidence committed together.                                                                                                                                   |
| Shared presentation        | The same structured record renders correctly for self, addressee, known bystander, unknown bystander and unseen known voice; quoted pronouns stay literal and no new middle-dot attribution appears.                                                                                                                      |
| Delayed memory             | Directed and overheard speech retains roles through cold hydration, consolidation, recall and restore. A mixed-recipient summary with supplied, omitted and unavailable exact support yields supported attribution, qualified gist or an actual required-source refusal respectively; unnamed identities remain distinct. |
| Natural cognition          | Matched personalities/current activities can lead to conversation, action, clarification or silence; a fixture selecting a reply proves wiring only.                                                                                                                                                                      |
| No membership              | Interleaved speech among several people remains correctly heard/attributed without joins/merges; panel closure and other speech do not revoke independent work or preview authority incorrectly.                                                                                                                          |
| Availability/recovery      | Every player Speak/Speak-to/Act entry point agrees on unavailable AI; receipt recovery still reports an earlier committed send without repeating it.                                                                                                                                                                      |
| Animal behavior            | Actual sound-only evidence reaches the native profile; skittish and calmer bindings yield real escape or continuation, repeated patterns preserve useful work, and shared safety/restore holds with zero animal model calls.                                                                                              |
| Privacy and cost           | Unknown identities and unheard text remain unknown, old generations cannot publish, and total measured preparation/provider/queue cost covers the complete episode.                                                                                                                                                       |

Prefer focused existing checks and suitable native/browser scenarios under [Verification](../../.agents/rules/verification.md). Do not add tests that merely mirror implementation. Live-model evaluation requires authorized execution within the shared spending ceiling. Fixtures, source inspection and static checks cannot establish spontaneous character quality.

## 14. Decisions, tradeoffs and expansion boundaries

The accepted simplifications are deliberate: one optional addressee, reliable directed perception for detected linguistic speech, stable supported individual recognition, names learned separately, no ordinary authoritative conversation membership and no semantic replyTo. They reduce social bookkeeping while preserving personal evidence and choice. Multiple explicit addressees, face/voice disguise, richer languages and complex turn-taking are later extensions. Evidence-dependent voice recognition and unfamiliar-source uncertainty consume the shared stealth contracts and SAD-A; they are not deferred behind those extensions.

The main tradeoff is that richer structured source input costs more preparation and model bytes than a sentence. Selection before hydration, shared preparation, derived rendering and existing compaction manage that cost without deleting meaning. The implementation must measure whether the complete experience fits existing allowances; this design does not purchase that answer through invented benchmarks or silently larger limits.

Actor/source dependencies must preserve useful grouping and freshness checks without requiring ordinary conversation membership.

No unresolved product decision is required to implement this selected baseline. Provisional gameplay tuning and broader capacity/behavioral qualification remain explicitly unmeasured work in the existing limits and implementation records; they do not authorize silent behavioral substitutions.

## Maintained records

- Implementation: [Speech and social perception, SPK00–SPK11](../maintainers/speech-and-social-perception.md).
- Limits and constraints: [Hearing and speech](../limits/hearing-and-speech.md), [Memory](../limits/memory.md), [Narration](../limits/narration.md), [Cognition](../limits/cognition.md), [AI execution](../limits/ai-execution.md) and [Native work](../limits/native-work.md).
- Related design: [Feature specification](speech-and-social-perception-feature-spec.md).
- General acoustic integration: [Feature specification](acoustic-stealth-feature-spec.md), [technical design](acoustic-stealth-tech-design.md), [physical-sound policy](../worlds/base/physical-sound.md), [ACS delivery](../maintainers/acoustic-stealth.md) and [constraints](../limits/acoustic-stealth.md).
- Source registration: [ND16](../maintainers/needs-design.md#nd16--hearing-and-communication-beyond-direct-path-speech) and its [hearing extension source topic](../hearing-and-speech.md#12-deliberate-extension-boundaries).
- Canonical contracts: [Hearing and speech](../hearing-and-speech.md), [Narration and conversations](../narration-and-conversations.md), [Memory architecture](../memory-architecture.md), [Knowledge](../knowledge.md), [Identity](../identity-and-references.md), [Save/load](../save-and-load.md), [Engine/world boundaries](../engine-and-world-boundaries.md) and [Performance](../performance.md).
- Bundled policy and character integration: [Observer knowledge](../worlds/base/knowledge.md), [Embodied survival](../worlds/base/survival.md), [Character feature specification](compelling-characters-feature-spec.md) and [Character technical design](compelling-characters-tech-design.md).

### Exact native source revisions

Known-needed original retrieval uses the existing native summary-source index and exact archived observer versions. A bounded witness window selects an eligible current parent before payload reads; capacity exhaustion is explicit. Required-evidence, pending-event and appraisal consumers share row/body admission and preserve the parent pin in their private freshness bindings. Creator additions derive summary facts from existing source records; uncommitted additions are not evidence for another addition in the same batch. The new partial source-reference index and routine-start index require consolidated query-plan/write-cost qualification, without a capacity claim.

Recall freshness and appraisal causes bind the record kind as well as native ID and revision. Native immediate bodily causes identify their real event source; selected remembered causes identify awareness, memory or summary. An observer record and a commitment sharing one occurrence cannot replace each other in retrieval or publication. Native evidence-ID lists used for outcome/utterance links remain separate from complete record keys. Grouped retrieval candidates retain every complete source rather than only the representative prose. Literal text is not rewritten by reference-marker matching.

Selected native source references use SHA-256 of the exact serialized current
source body, matching persisted personal-account revisions. The domain uses pinned
`@noble/hashes` 2.0.1 (MIT) for this pure calculation; it introduces no Node crypto,
I/O or provider dependency into deterministic transitions. The [upstream API](https://github.com/paulmillr/noble-hashes/tree/2.0.1)
is the package implementation, rather than a locally maintained hash algorithm.
Hash only selected sources at preparation/publication, not all retained experience
on each simulation interval. Full source comparison and owning scope remain native
publication prerequisites; a hash alone grants no evidence or permission.
