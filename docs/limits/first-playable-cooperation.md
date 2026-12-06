# First-playable cooperation — limits and constraints

The [four residents](../worlds/base/first-playable-people.md) remain the selected cast. [Personal cooperation](#cpl09--goals-and-personal-cooperation) replaces the earlier rules for formal social arrangements as the target. The figures below distinguish those rules from the protections that still apply to [actual item offers](base-world.md). [CP](../maintainers/first-playable-cooperation.md) tracks delivery and evidence.

## CPL01 — Four authored initially non-hostile residents

**Selected:** Ada, Peacock Mercenary, Mara and Tavin. Kest/Orin remain separate authored opposition. Four is scenario content, not an engine population bound. **Reason:** enough different company to make choice and later consequence meaningful while reusing established identities and useful starting content. **Restrictiveness:** appropriate first-playable scope, unmeasured. **Change trigger:** actual player experience identifies a missing distinct role that an existing person's opportunities cannot provide; no filler fifth resident is required. CP01/CP10 retain implementation and independent-behavior acceptance.

## CPL02 — Pending offers and finite deadlines

**Provisional for item offers.** The first-playable profile allows 7,200 game seconds to answer a gift or barter offer. At 60 game seconds per real second that gives two minutes. The previous 1,800 allowed only thirty seconds for reading, a possible NPC response and review. Expiry bounds stale consent. Show the deadline, preserve it across restore and require fresh agreement for renewal. CP02 and CP10 still need evidence about reading and reply time at different speeds.

The earlier structured invitations used that same pending deadline. Accepted help, guidance and hunts lasted 14,400 game seconds and truces lasted 7,200. These durations lack player validation and no longer govern ordinary plans. People can agree to their own times and disagree over what they meant.

## CPL03 — Physical episodes and pairwise coordination

**Superseded for ordinary plans.** The earlier outings paired two people and allowed one accepted physical episode per person. Alliances and truces used no slot. Multiple pairs could pursue the same animal without reserving it. This simplified consent and work scheduling but excluded overlapping arrangements. People can coordinate in groups and keep competing intentions. If a task such as joint lifting requires coordinated physical work, establish readiness, consent to each contribution, control of the work and what happens when someone leaves.

## CPL04 — Admission and inbox growth

**Provisional for structured offers.** The first-playable profile counts at most three outgoing and six incoming pending offers per person across participating activities, with one pending offer per pair in the target. This lets the small cast approach one another while bounding preparation for a popular recipient. A sender limit alone would leave the inbox unbounded. Refuse excess offers before recording them or calling a model. Reveal no other relationships, queue nothing and evict nothing.

These limits apply to actual offers, including gifts and barter. They cannot silence an ordinary request or cap friendships. Reconsider them if legitimate exchanges are blocked or CP09 finds excessive work. The earlier alliance records had no separate lifetime count limit. Admission limits never authorize discarding protected history.

**Target change, CP02.** Keep the [BW11](base-world.md#bw11) party and transaction limits. Showing goods costs evidence space but occupies no offer slot. Remove exclusive pending use of a lot so multiple people can bid. Keep nonoverlap inside each transaction. This increases affected reviews and index entries on stock changes, bounded by offers involving the holder and lines per offer. Measure that cost and nested dependencies separately. Never restore lost consent or allocate the same unit twice. Minimal withdrawal handles can outlive receipts, even when the sender forgets the details. Retain only through a known ending, withdrawal or deadline. Page by sender and charge actual retained bytes.

## CPL05 — Local reception and personal knowledge

**Personal evidence.** The earlier formal proposals required mutual perception within speaking reach. Ordinary communication follows the actual channel, including its reach, audience and recognition rules. [Speech and hearing](../maintainers/speech-and-social-perception.md) owns those conditions. One person can withdraw privately. Another can learn of it through what reaches them, including an informative failed attempt where appropriate. No shared map, remote tracking or global reputation reveals hidden changes.

## CPL06 — Exact help and actual yield

**Superseded as a menu of possible requests.** Earlier activities covered one known recipe and quantity, one exact object and destination, one camp phase or one animal already observed. Remembered sightings allowed time to reply without freezing the animal or revealing its current location. These choices made costs clear but excluded plans made before a sighting and unfamiliar errands.

People can ask freely. Actual skills, access, time, sight and materials still constrain performance. No automatic execution, speed benefit, assigned role or division of future goods follows from asking. Harvest and exchange still require real goods. Lending services, escrow and joint lifting need their own supporting rules. CP04–06 cover useful contributions and failures.

## CPL07 — Social compacts without hidden powers

**Independent restraint.** The earlier formal alliance lasted until withdrawal or loss of eligibility. Accepting a formal truce cancelled certain pending actions. Both restrictions are superseded. People can interpret allegiance differently and choose independently whether to stop. This preserves the possibility of disagreement and betrayal. No universal affinity threshold, automatic reward, immunity or grant of property or bodily control follows. Capture, restraint, compelled submission and enforceable institutions need separate design. CP07 and CP10 check understandable consequences.

## CPL08 — Retained history, preparation and operating work

**No separate history size limit.** Personal evidence, notes and receipts can accumulate under their existing retention and privacy rules. Earlier formal episodes left the active set after recording the outcome. Participant and pair indexes reduced repeated searches while live compacts could still grow with the number of pairs. A short result page alone bounds neither work nor total storage.

Prefer exact references, relevant participants and due times before reading detail. Reuse work while its evidence remains valid. Identify partial search results and refuse operations missing required evidence. This feature introduces no resident polling, per-step model calls, automatic retries, invitation queue or duplicate cooperation diary. Existing admission, privacy and spending protections apply. CP09 distinguishes measured cold and warm costs from unverified capacity.

## CPL09 — Goals and personal cooperation

**No common count or duration.** [Goals and intentions](../features/goals-and-intentions/README.md) allows overlapping aims, uncertain duties and changing groups. No qualifying phrase, promise count, fixed reminder lead time or required rate of assent defines ordinary cooperation. The earlier promise list and offer limits cannot restrict how many people, errands, changes or reminders can matter to someone. Attention, memory, competing work and world conditions can still limit what a person does. Add restrictions only for a demonstrated need.

Social claims alone cannot block physical action. Actual barriers, effective world rules and protected controls still apply. Immediate item exchange deliberately limits deception during the swap. Both sides transfer together or neither does, so nobody can take payment between halves. Future favors remain uncertain.

**Preparation and retention, AG14/CP09.** Remove lifetime goal and promise admission counts. Preserve request, byte, active execution, scheduling and display budgets. Retained history, annotations and supported details grow with actual use. Even active concerns and their links can grow independently of a short context. Repeated full scans, cloning goal lists, expanding all related evidence before paging or waking on every tick would be too costly. Fund changed rows and due work, page by personal scope, coalesce pending refreshes, expose incomplete results and measure candidates visited before limiting output. Keep a useful continuation for omitted material. Reject an unfundable write without eviction or partial publication. Calibration remains open in the [isolated comparisons](../technical/goals-and-intentions/README.md#experiments).

**Journal search.** Each page returns up to 20 plans and 20 private notes and examines at most 128 records per collection. A text query uses at most 512 bytes. These provisional bounds keep a private read brief even with many hidden or nonmatching records. Continue after the last examined record under the same filter and revision. The read reports when it hit the examination bound. Keep the range or change the bounds based on the cold and sparse reads in CP09.

**Nearby speech.** From one remembered turn, examine at most 48 ordered speech records in each direction. Show up to three retained, eligible turns per side from the same recognized person and within 600 game seconds. The window bounds an optional context read. Earlier and later speech remains separately searchable. Compare the window against exact permitted records in CP09 before calibrating it.

## Maintained records

- Implementation: [CP01–CP10](../maintainers/first-playable-cooperation.md), [personal intentions](../maintainers/agent-agency.md#ag14--personal-intentions-and-remembering-to-act), integrated [FPV](../maintainers/first-playable-validation.md).
- Related contract/design: [Feature](../projects/first-playable-cooperation-feature-spec.md), [technical design](../technical/goals-and-intentions/README.md), [world policy](../worlds/base/first-playable-people.md).
- Shared limits: [Base-world defaults](base-world.md), [memory](memory.md), [cognition](cognition.md), [native work](native-work.md), [persistence](persistence.md).
