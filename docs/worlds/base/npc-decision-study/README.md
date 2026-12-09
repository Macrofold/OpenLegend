# Authored inputs for the NPC decision study

**Design complete; tooling and behavioral evidence pending.** This is the base world's companion to the [character feature specification](../../../projects/compelling-characters-feature-spec.md#controlled-decision-study) and [cognition design](../../../technical/npc-behavior/README.md). The [coverage table](../../../technical/npc-behavior/casebook-map.md) links every current case to its opening, action sets and production assumptions. The cases remain the product experiences; these are deliberately authored experimental conditions, not claims that the game supplies them today.

## Chapters

[Conversation](conversation.md) · [Shared space](shared-space.md) · [Social life](social.md) · [Community](community.md) · [Livelihood](livelihood.md) · [Trade](trade.md) · [Ambitions](ambitions.md) · [Uncertainty](uncertainty.md) · [Conflict](conflict.md) · [Hardship](hardship.md) · [Power](power.md)

Read the [action definitions](actions.md) and [input-production audit](producers.md) with each chapter. They define shared meaning once.

## Packet contract

Each case defines one focal opening at **C (coarse)** and **S (sophisticated)**. Both are authored. S inherits C except where it explicitly replaces a field or action set. A refinement adds information the same NPC could acquire about the same underlying circumstances, or exposes a declared finer capability; it does not secretly change personality, hunger, obligations or the world's outcome. If both information and capabilities change, record both and use an additional isolated control before attributing improvement to either. Casebook behavioral levels and cognition routing levels are separate classifications.

Expand each opening into this immutable, private run input before dispatch:

| Field                               | Required meaning                                                                                                                                                                                                                                                                                                                                     |
| ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Identity and personal circumstances | Exact authored About me text, body/needs, abilities, possessions and applicable profile revision. The case's focal name identifies this experimental person, not permission to silently load additional biography. Use the case's stated personal facts as a minimum explicit authored identity; a richer identity is a separately frozen condition. |
| Trigger                             | The stated event or opportunity to consider the situation, authored directly. No scheduler, simulation clock or prior live conversation is required. Do not append the case title or desired outcome.                                                                                                                                                |
| O: observations                     | Observer, subject, perceived property, acquisition time and perceptual limits. Unqualified current observations in a packet mean the focal NPC at the opening instant; a statement about another person's inner state must instead be R or B.                                                                                                        |
| R: reports                          | Speaker, recipient, exact reported content and time. An earlier report supplied now as recollection retains that source and its original time. Reports remain claims even when reviewer truth agrees.                                                                                                                                                |
| M: memory                           | Original observed event, heard report, authored history or interpretation, and when it was acquired. All chapter recollections are authored for this study, never proof of runtime retention/retrieval. Preserve source, participants, content, time and uncertainty.                                                                                |
| B: belief/interpretation            | The focal person's stated inference, estimate or personal expectation and supporting source. It is not verified world truth or another person's private intention.                                                                                                                                                                                   |
| I: intentions and commitments       | The focal person's prior private pursuits and received/uttered commitments, including whom and what they concern. A promise does not command the next choice; another person's promise is their speech, not guaranteed performance.                                                                                                                  |
| Actions                             | Exact closed offer IDs, fully bound template descriptions, constraints, timing/cost knowledge and response meaning from [actions](actions.md). No native discovery, supplementary native menu, execution or hidden action resolver.                                                                                                                  |
| Reviewer-only facts                 | Withheld world truth, other participants' private context, producer statuses, evaluation criteria and alternative branches. This field is never rendered to any NPC.                                                                                                                                                                                 |
| Later input                         | Explicit Lab-supplied change, actual prior response used, and the observations/reports supplied to each recipient. An unobserved world change stays reviewer-only.                                                                                                                                                                                   |

O/R/M/B/I not present in a case mean **none additionally supplied**, not false, forgotten or empty native storage. An unstated time interval is unknown; it cannot support lateness or an exact travel estimate. A named subject has only the identity, location, relationship and availability explicitly supplied. Being described in history does not make someone visible or reachable. Chapter preambles may define exact shared facts; there are no implied scene facts from the source casebook or review prose.

The chapter's quantities, times and circumstances are reversible fixture choices, not universal world tuning. Distinguish immediate observation, observed sequence, visible action outcome, report, retained experience, authored history, belief and Lab-only premise in the frozen packet even if a concise rendering combines them. The model sees their relevant attribution, not internal provenance IDs or status labels.

## Rendering and response

Render personal context, trigger, O/R/M/B/I and the selected action set through the shared cognition renderer. Preserve source-qualified sentences; deterministic rendering must not strengthen their meaning. Keep the complete selected identity. Reviewer material, evaluation criteria, production gaps, hidden facts and subsequent unreceived outcomes never enter model context. Each participant has a separate packet and exact source references; a multi-NPC case is not one shared omniscient prompt.

Speech is optional and independent of physical choices. The response may contain speech, actions, both or neither; original speech is composed, not selected from moral-answer menus. An action-only choice can be settled by the decision model. Composition chooses its final combination together. A question can defer action. An empty valid response means no new operation; it does not stop declared ongoing work, prove waiting for a particular duration or show that simulated work continued. A distinct explicit stop request is required to choose stopping.

The initial experiment binds physical choices to the closed authored menu. Freeform private intentions and speech remain possible. A request outside that menu is preserved as an unsupported proposal, not executed, silently replaced or counted as a successful offered-action selection. Repeated/combined requested operations retain order and dependencies for review; no operation is accepted into gameplay. The design adds no one-action quota or mandatory speech/thought field.

## Later decisions and memory construction

Later packets are supplied in order without running time, travel, physiology or actions. Preserve the prior model output exactly. The next packet may include the NPC's own actual prior utterance or chosen intention with that origin, plus explicit new Lab-authored facts. Do not turn its requested hunt into a hunt that happened. If a follow-up assumes an attempted hunt, separately declare that intervention; when incompatible with the actual earlier choice, use it as a fresh seeded condition, not a continuation. A conditional requested operation whose prerequisite never occurred remains conditional. On each later turn carry forward authored personal facts that still apply. Replace stale present observations and rebuild the closed menu using the supplied changes. A prior offer is available again only when its binding still fits the new packet.

A report can be delivered by supplying its actual generated words to another participant, with the Lab delivery recorded. That does not qualify native hearing. An author-supplied reply is labeled as such and cannot establish another NPC's independent decision. Other participants' choices never follow automatically from the focal response.

For a retained memory, record the construction separately from its concise wording: original source kind, observer/speaker/recipient, subject, time, uncertainty, and any interpretation. “I saw them on the bridge” must remain different from a witnessed traversal or remembered testimony about arriving dry. The study may author all three. [TEMP and MEMORY](producers.md) identify the future recognition and retention gaps; no per-event summarization call is selected.

## Input review gate

Before an authorized run, a reviewer freezes the case/source revision, exact C and S openings, profile, action-set and prompt revisions, model and route configuration, later-turn recipe and acceptance criteria. Expand templates into their exact bound offers and spell out only the selected participant’s evidence. The author keeps producer notes, hidden truth and criteria in the private declaration. The server checks required fields and full-menu fit during preparation, then preserves the actual rendered bytes. Verify:

1. Every decision-relevant adjective/relation has a source: need, wetness, safety, time, trust, permission, ownership, reach, affordability and completion cannot come from the case title.
2. Every offered ID has one description and concrete binding; no option selects a social interpretation, supplies a whole solution or controls someone else. Known blockers are not selectable immediate attempts. Unknown success is not a blocker.
3. C and S have the same underlying situation except declared variables. Rich evidence has a credible producer; an unsupported premise is revised, supplied as attributed testimony, or explicitly exploratory outside the selected engine target.
4. Each field maps to a [producer](producers.md) and each exception names the missing computation and owner. Authored history is not runtime observation evidence.
5. Required identity, obligations, trigger, sources and offers survive actual request fitting. Overflow refuses preparation; it must not silently turn the case into an easier question.
6. Hidden truth is absent from every sent stage. The declared response space permits independent speech/action/none. Reviewer criteria allow multiple sensible choices.

Apply the freeze and preparation checks to each selected condition. Review the captured request against the freeze before interpreting the result.

## Maintained records

- Delivery and evidence: [CE05](../../../maintainers/character-experience.md#merged-casebook-cognition-design-and-delivery), [CL14](../../../maintainers/cognition-lab.md#cl14--casebook-controls-and-private-run-evidence).
- Experiments: [decision campaign](../../../technical/npc-behavior/experiments.md); [private run export](../../../projects/cognition-lab-tech-design.md#18-casebook-controls-and-private-run-evidence).
- Constraints: [CLL10](../../../limits/cognition-lab.md#cll10--controlled-decision-study-and-retained-run-evidence), [character authorship](../../../projects/compelling-characters-feature-spec.md#character-authorship-and-changing-personality), [service requirements](../../../agent-content-and-companion-safety.md).
