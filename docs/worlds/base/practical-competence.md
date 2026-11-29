# Sling handling, practice and coaching in the base world

**Selected behavior implemented October 6, 2026; delayed-shot coaching observation still needs the [PC04 repair](../../maintainers/practical-competence.md#pc04--voluntary-coaching), and human appreciation remains unqualified.** This is the first concrete DG14 consumer of the [world-authored character skill specification](../../projects/authored-stats-feature-spec.md). It owns the selected skill, progression, target and coaching rules. The generic action, state, knowledge and permission owners remain authoritative. This is a small addition to an already usable sling, not a required skill tree for the first playable.

## Why this activity

A player who has invented or obtained a usable sling can already hunt with it. Practice should make that existing capability more dependable without creating a new dice procedure, increasing damage or making the beginner unable to participate.

The base-world clock advances one game minute per real second at ordinary speed. When sling handling was selected, cord preparation took 60 game seconds and cooking took 90; a small duration improvement saved only a fraction of a real second, which was a weak reason to add progression. The October 15 [everyday-work pacing](time.md#everyday-work-durations) changes cord preparation to 600 game seconds (ten real seconds at normal speed). That changes the timing example, without selecting a new crafting skill or changing the sling practice rules. [Current clock](time.md#clock-and-fallback-horizon), [cord method](items.md#cordage-manufacture-and-reuse), [action defaults](../../../packages/domain/src/worlds/base/actions.ts).

Current hunting, explicit aiming and inert practice share [straight projectile flight](ranged-counterplay.md). Preparation holds ammunition without spending it; a valid release spends once. Practice improves the captured handling used only when an aware, capable body can physically evade a crossing. The released ray has no random heading error; movement, cover, actual body shape and a chosen shield determine contact. This replaces immediate hit/injury and the old extra fleeing multiplier. It does not add a general ballistic simulation.

The character must approach within the tool's actual firing range; the selected world owns approach and preparation tuning. Omitted ranged support supplies no offer or equipped shortcut.

## Sling handling

The installed sling-handling definition owns the two rank labels, current progress/effect descriptions, evidence wording, practice/coaching offers, current practice/feedback activity labels and spoken coaching eligibility. The selected ranged rule supplies the current hunting activity label. Shared presentation renders those permitted descriptions; actual release counts and the accuracy benefit use that same definition. A visible activity label conveys observed work without revealing private practice history. The shipped definition requires spoken communication and manual work, while shared consent, speech restrictions and independently chosen feedback remain authoritative. Omitting the definition supplies no sling labels, practice progress or coaching offers. [Contrasting definition and persistence evidence](../../verification/world-engine-boundaries.md#ranged-rules-materials-replacement-life-and-practice) and the [full review](../../verification/world-engine-boundaries.md#requested-full-review--october-14-2026) preserve the bundled tuning below.

The base world’s **Sling handling** character skill has two authored states:

| Value | Player-facing meaning                | Mechanical effect                                  |
| ----- | ------------------------------------ | -------------------------------------------------- |
| 0     | Still becoming practiced with slings | Ordinary base sling handling                       |
| 1     | Practiced with slings                | Add one quarter of the gap from base handling to 1 |

This applies to the supported sling-like mechanism across eligible admitted definitions, including an invented sling. A cosmetic rename or equivalent recipe does not create another skill track. It does not apply to bows, throwing by hand, melee weapons or arbitrary items named sling.

For authored accuracy **a**, practiced handling is **a + 0.25 × (1 − a)**, separate from the unchanged weapon-authoring range of 0.6–0.9. Capture this value once at release. It reduces the chance of a successful [qualified bodily evasion](skilled-action-execution.md#physical-arrow-and-local-evasion); it does not rotate the shot or promise a hit. Release draws no randomness. Only an uncertain, physically feasible local response consumes the saved contest draw, once at its actual crossing. Inert or unable bodies receive geometric contact without an invented dodge roll.

| Authored base handling | Unpracticed | Practiced |
| ---------------------- | ----------- | --------- |
| 0.60                   | 60%         | 70%       |
| 0.75                   | 75%         | 81.25%    |
| 0.90                   | 90%         | 92.5%     |

These are arithmetic illustrations, not measured hit rates or human appreciation. A higher-quality sling remains steadier at either skill level. Practice cannot prevent misses caused by movement or cover; percentages appear only when the character may know the inputs.

The skill changes no damage, ammunition, range, target eligibility or animal behavior. It creates no projectile, obstacle penetration, practice-target food or permission to attack a protected person.

## Starting and enduring state

New applicable person characters explicitly start at 0 unless the creator deliberately authors a practiced starting character. Ada explicitly starts at 1 in the prepared world, without replacing her personality or goals. Other applicable people start at 0. A confident biography or model reply is not the mechanical grant. An authored starting skill level is identified as such rather than supported by invented past lessons.

Creator-authorized installation/initialization explicitly supplies 0 for applicable characters without an existing value, preserving their current shooting performance. It does not silently repair missing state or convert incompatible development saves. The creator can review different authored starting values through existing authority; earned support remains separately derived and cannot be overwritten as another mutable skill value. Count new qualifying experience prospectively after activation; do not infer a lifetime total from anecdotes or silently scan and reclassify every historical action.

Animals and other inapplicable bodies do not receive a default human skill. Missing, unsupported, unknown and private are not interchangeable with 0. A required invalid skill definition is an unavailable consumer to repair through its owner, not a reason to overwrite existing character information.

An earned skill level persists for that character in that world. Ordinary absence, a missed shot, failed adventure, body recovery, replacing a sling or changing control between human and AI does not cause skill loss. Reconnect and current-format reopening retain the same value and supporting progression. This profile adds no decay, daily practice quota, paid boost or penalty on death; other actual consequences remain with their owners.

## What earns the improvement

The independent route requires **six qualifying released sling shots**. A second route requires **three qualifying released shots and one completed coaching episode**. Hunting and inert-target practice can be mixed. Hits and misses both qualify. The shot observed in coaching counts among those three; it is not a hidden extra requirement.

A qualifying release must be an actual admitted use by this character of the supported sling mechanism, with the real compatible projectile consumed and a committed release record. Practice credit follows release; the later flight need not have hit or finished. Starting an action, talking about an action or seeing another person's shot is insufficient. Only the actor who performed the release gains its practice evidence.

| Event                                                                            | Practice consequence                                                               |
| -------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| A valid hunting shot hits or misses                                              | One release toward the finite requirement                                          |
| A valid inert-target practice shot hits or misses                                | The same one release                                                               |
| The animal moves out of range before a release                                   | No shot, no projectile debit and no practice credit under the existing action rule |
| Preparation is canceled before release                                           | No credit; the actual action's material/work consequences remain                   |
| Another observer praises the shot                                                | No additional release or proficiency                                               |
| A duplicate receipt, refresh, caption replay or reconnect shows the result again | The original release remains counted once                                          |
| A player changes a sling's name or changes to another eligible sling             | Existing progress continues; no new reward track                                   |
| The character is already practiced                                               | Ordinary shots still occur, but there is no further rank, currency or overflow XP  |

The qualifying shot uses the skill level the character had when it was resolved. Any improvement earned from that event applies to subsequent shots. Completing coaching after three to five existing releases can likewise grant the improvement then, without changing those past results. Completing it before the third release preserves the episode until the character finishes their own required practice. After six releases, coaching adds no further mechanical bonus.

This is a deliberately short authored learning approximation, not a scientific model of acquiring real sling skill. It gives a modest early distinction without an indefinitely repeatable reward economy. Six ordinary practice shots at the same target are legitimate play. The feature does not need a daily limit, novelty judge, kill requirement or escalating target difficulty to stop a reward that already ends.

## A peaceful practice route

The prepared first scene provides **one visible inert practice target**, with a clear supported place from which to use it. This is authored scene content, independent of shelter construction and general target manufacturing. The first target is reusable and yields no health damage, corpse, loot, harvest, repair reward or currency.

**Practice one sling shot** is the separate supported action. Hunting still accepts living animals; the inert target has neither animal state nor health. The practice action uses the actual eligible sling and one compatible projectile, ordinary approach, the current 18-game-second windup and release-time reach/clearance/material checks. The release records handling normally, but an inert target cannot evade: its hit or miss follows actual projectile/body geometry, with no release-heading or dodge random draw.

Practice uses the same physical flight as other supported shots. This practice profile adds no arcing trajectory, recoverable landing item, wind correction or fine motor diagnosis. The inert mark takes no injury. Someone entering a clear lane after release can intercept the shot and suffer its installed effect. A harmless projectile stops harmlessly. An interception earns no hit on the practice mark. [Projectile contact and practice scoring](ranged-counterplay.md#practice-defense-and-evidence)

The admitted firing position and target must satisfy the family's real safe-clearance rule before release. If the space becomes blocked, stop before the shot and explain only facts the player may know. Clearance checks current geometry and the whole living body along the firing segment, including a body crossing an endpoint, using the authored 0.25-unit horizontal margin and actual body widths/heights. Conservative candidate selection includes a body whose feet are below an elevated shot. Coaching feedback requires the existing person capabilities and the authored 1.6-unit communication reach.

The target admits **one active practice shooter at a time** in this first profile. A second request gets a clear current-use explanation and no queued future shot. It does not reserve the whole clearing or prevent ordinary unrelated actions.

A projectile is consumed once when a valid shot releases, hit or miss, just as in current hunting. Do not refund it because the target is inert. Existing ammunition manufacture/gathering supplies further attempts; a future recovery mechanic would need its own real object outcome and conservation. There is no automatic firing loop or free ammunition grant attached to opening the practice interface.

Once practice windup begins, the shot cannot be suspended for unrelated physical work. Explicit cancellation or a permitted replacing action before release ends preparation without a projectile debit or practice credit; elapsed time remains spent. After release, the actual debit, hit/miss and credit remain. Current-format saving/reopening preserves a still-active shot under its existing participation contract and rechecks its conditions, without refund or replay. Continuously present NPC work resumes once. Paused startup/load waits for verified human control to reconnect rather than treating transport reset as departure. An existing departure or resuming without that character's verified presence still cancels unfinished work under the [continuation contract](../../save-and-load.md#continuation-and-identity); records of completed shots and the character’s skill level survive. Saving grants no exception to genuine departure.

The player can stop after any shot or choose another explicit shot. Training remains available after becoming practiced if someone simply enjoys comparing equipment, but the interface plainly says there is no further handling advancement in this profile. The ordinary hunting route remains fully available to a beginner who never uses the target.

## One useful coaching episode

The first coaching episode has **one already-practiced coach and one willing learner**, with at most one active episode per participant. Both must use the supported person/action capabilities. A public expert title, recipe ownership, eloquent speech, private belief or newly purchased model tier does not establish the coach’s sling-handling skill level.

The participants agree to this episode through ordinary interaction and each actor's actual choice. Agreeing reserves no future attendance. An NPC decides whether to participate from their own circumstances; a human supplies their own choice. Another actor cannot start a lesson on their behalf.

The agreed episode consists of three observable parts:

1. The coach is actually present and able to observe at least one of the learner's qualifying releases and its visible result.
2. Both deliberately participate in a short contextual **Give/receive sling coaching** activity after that observation. The guided-feedback duration is **30 game seconds**, with ordinary reach/communication and current work restrictions.
3. Completion records the actual coaching episode once and tells the learner what independent practice remains.

**Current integration gap — October 15, 2026.** These remain the accepted lesson requirements. Since shots gained finite travel, the current bridge marks observation and enables feedback at release, before the coach has witnessed a later hit, miss or obstruction; its installed observation message already claims a visible result. [PC04](../../maintainers/practical-competence.md#pc04--voluntary-coaching) tracks connecting the actual outcome and coach's permitted observation before that feedback becomes eligible. Original October 6 coaching evidence qualified the earlier immediate-outcome implementation and does not establish this changed timing. Independent practice credit correctly remains at release; this audit does not implement the coaching repair or infer an unseen result.

The guided activity supplies mechanically true instruction about this supported method and the permitted observed result. It does not grade a human's prose or require the model to invent a posture error, hidden release timing or wind direction. The action panel can explain the demonstrated rule and remaining requirement without quoting it as words an NPC never said. Any spoken advice remains actual chosen speech under the conversation owner.

Before completion, either person can leave or withdraw. Already released shots still count independently; incomplete observation/feedback supplies no lesson credit. A completed episode remains valid after the pair part and imposes no promise, relationship label, gratitude, payment or ongoing duty. One episode is enough; repeating it with the same or another teacher does not stack.

Declining or withdrawing one's own current episode remains available during a deliberate manual pause, including after stopping earlier work or reopening the saved world. The exact episode and participants must still match, and current control, presence, maintenance and storage safeguards still apply. This permits ending consent; new requests and guided feedback still require a running world and eligible communicating participants. Displayed choices refresh when the episode or pause reason changes. [Full review](../../verification/world-engine-boundaries.md#requested-full-review--october-14-2026).

Current Teach grants recipe knowledge and is not this coaching activity. Teaching how to manufacture a sling does not grant handling proficiency, and coaching handling does not disclose a private sling recipe or teach its manufacture. Knowing a learned hunting sequence remains separate tentative knowledge under the action-experience owner.

No fee or lesson marketplace is selected for this first world profile. A player who cannot find a willing teacher retains the six-release route. The coach may find the interaction socially worthwhile, but the system does not pay them XP for recruiting learners or require them to remain available.

## Personal evidence, change and correction

The learner can inspect their own number of qualifying releases, completed-coaching status, current skill level and where it applies. Others learn only through their own permitted observation or deliberate disclosure. A public rule definition does not expose another character's practice history, teacher identity, exact private value or an animal's hidden condition.

Progress uses actual action and participation records under their existing owners. There is no separate autobiographical essay after every shot. A compact progress record needs at most the six qualifying release references and one completed-episode reference for this initial consumer. When coaching grants the improvement early, keep filling that bounded independent support with later real releases up to six, without awarding more progression. If the lesson is subsequently invalidated, six independent releases still support the earned skill level; authoritative action evidence and required identity/conversation information keep their existing retention rules and are not truncated to fit that display.

Ordinary memory compaction does not remove an earned skill level. An explicit correction, evidence revocation or privacy overlay is reconciled against independent lawful support through the existing evidence/state owners. If sole required support is invalidated, suppress the unsupported benefit and explain the permitted remaining requirement instead of inventing replacement practice. No record is restored around a privacy revocation by loading an older save. An actual historical shot is not rerolled or refunded when a later correction changes future eligibility.

Supported live rule revisions retain historical results and use the existing active-work/version owner. No automatic rebalancing, compatibility migration or silent reset is selected. Exporting a sling definition or importing it into another world transfers neither the character's practice nor another person's coaching history. A destination's actual character and authored law determine the character’s skill there.

## Qualification and expansion

[October 6 qualification](../../verification/practical-competence.md) records native, PostgreSQL, browser and genuine NPC-choice evidence separately. It does not prove human appreciation. Required comparisons include a beginner hunting normally, independent target practice, a voluntary coached episode, missed and blocked shots, a reused result, a changed sling, an absent/declining teacher, an interrupted lesson, scoped hidden factors and current-format return. Compare complete play with ordinary sling use; a working counter and exact arithmetic do not prove a worthwhile feature.

The implemented effect and short requirements should be revised or omitted if players feel obliged to exhaust the target before doing anything fun, cannot notice the benefit or see no value in the coaching encounter. Do not solve that failure by lowering the beginner's current accuracy, adding kill XP, stretching the training time or selling a shortcut.

A second character skill needs a different actual benefit and its own evidence. The proposed [bow handling profile](physical-combat.md#bow-handling-and-spread) owns its separate spread benefit and release evidence. Practical crafting, broad mastery, personality change, general teaching of learned activities and a new sling uncertainty curve do not follow automatically from the sling profile.

## Maintained records

- Product behavior, research and critique: [authored stats, DG14 expansion](../../projects/authored-stats-feature-spec.md).
- Implemented selected bounds and broader proposal rationale: [authored-stat limits](../../limits/authored-stats.md).
- Focused new consumer work: [character skills and sling practice](../../maintainers/practical-competence.md); shared EWF, action, state and knowledge tasks retain their own acceptance.
- Scoped technical counterpart: [sling handling](../../projects/authored-stats-tech-design.md).
- Current action evidence and method learning: [action experience](../../action-experience.md).
