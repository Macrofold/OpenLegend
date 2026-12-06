# Injuries, recovery and care — DG21 / ND05 delivery

**Status: selected design complete. The fitted person puncture trial has a native implementation, with broader runtime delivery and gameplay qualification open.** The [feature specification](../projects/recovery-and-care-feature-spec.md) and [technical design](../projects/recovery-and-care-tech-design.md) own the selected behavior and implementation contracts. The [base-world profile](../worlds/base/recovery-and-care.md) owns fictional injuries, treatments and tuning, and the [CARE limit inventory](../limits/recovery-and-care.md) records their scope, reasons and expansion triggers. This is the focused delivery owner for [DG21 / ND05](needs-design.md#dg21--injury-illness-and-useful-care), coordinating ACT04, BW14, actions, time, perception and persistence without replacing them.

Current runtime has health damage and healing, wetness, burning, death and separately treatable death scars. Sleep restores energy and eating restores fullness. The fitted contact trial stores independent active wounds and supports self-care for human punctures. Ordinary camp health recovery remains open.

## Selection and delivery applicability

The complete selected journey runs from a real harmful contact through a particular persistent injury, readable functional consequences, a useful response and a worthwhile next activity. Injuries are individual effects, not another needs bar or mandatory body-slot graph. A temporary injury persists until its specified recovery transition; a lasting injury persists until an effective supported treatment changes it. There is no character-level injury-count limit. Ordinary health recovery remains useful separately from curing an injury. Illness and detailed anatomical hit detection retain their own conditional scope.

| Work   | Outcome                                                                                     | Dependencies                                                                        |
| ------ | ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| CARE00 | Complete the selected injury/care design and reconcile its existing dependencies.           | Design-only; closes no runtime gate.                                                |
| CARE01 | Restore ordinary health through the existing bodily and action owners.                      | CARE00; can be delivered without enabling traumatic injuries.                       |
| CARE02 | Preserve understandable actions, interruption, participation and current-format continuity. | Integrates CARE01/03/06/07/08 at their real caller boundaries.                      |
| CARE03 | Apply supported self-care or willing assistance to exact injuries and real supplies.        | CARE06 definition/transition foundation; reuse CARE01's camp discovery.             |
| CARE04 | Select a distinct illness only when it contributes a different worthwhile choice.           | Separate future selection; not a gate on this injury release.                       |
| CARE05 | Qualify complete gameplay, operating cost and scale.                                        | Complete selected CARE01/02/03/06/07/08 integration.                                |
| CARE06 | Persist individual injuries and apply shared functional effects efficiently.                | CARE00; includes shared status storage, preparation and time refactors.             |
| CARE07 | Derive plausible injuries from authoritative harm with honest cause/location precision.     | CARE06 definitions/atomic transitions; keep ordinary trauma activation gated below. |
| CARE08 | Show permitted injuries, treatments and remembered outcomes.                                | CARE06 records plus CARE03/07 vocabulary and real outcomes.                         |

Enable random sustained injuries in ordinary play only after their selected self-care, explanation, lifecycle, shared consumers and required correctness passes are integrated. Engineering slices and controlled fixtures may precede that boundary; a harm-only slice is not the playable release. Detailed delivery/verification procedure remains in the technical design, not a second task list here.

## CARE00 — Selected injury and care design

- [x] Complete and review the paired specification, world profile, limits and staged delivery contracts. The selected first-delivery decisions, engine/world and consumer source review, affected-link checks and formatting are complete (October 25, 2026). DG21/ND05 close this care design slice. [CTR11–CTR14](combat-and-threat-responses.md#physical-combat-contact-delivery) owns the separate posed combat design and delivery. Diagnosis, illness, rescue and deeper treatment families retain separate scope. Implementation, performance measurements and play qualification below remain open.

**Exit:** an implementer can follow the selected records, transitions, contact selection, treatment rules, caller map and acceptance matrix without inventing missing gameplay policy. Design completion grants no runtime implementation authority.

## CARE01 — Recover after surviving an encounter

- [ ] Use the paired technical contract against the current body, action, time and participation owners. Preserve the selected death/Continue/scar law and the future world-owned-body seam under [EWF03](extensible-world-foundation.md#ewf03--extract-default-body-and-need-policies-through-real-consumers); this consumer does not complete optional-health worlds or a general disease framework.
- [ ] Deliver the selected material-free **Recover at camp** activity for a living, awake human with lost ordinary health. Apply the authored reach, duration, food/energy eligibility and interruption rules in the world profile. With [SV11](first-playable-survival.md#sv11--multi-day-human-food-pacing), share its severe-tier and projected-reserve check across offers and execution; emergency treatment stays available. A lit flame, bed, shelter, helper, new skill or supply item is not required.
- [ ] At valid completion, restore ordinary health through its existing owner with any applicable injury effect. Do not cure an injury, remove scars, refill food/energy, extinguish burning, cure an illness, revive a dead body, relocate the person or alter someone else's body by implication. Mere progress toward completion grants no healing; actual disqualifying damage at the completion boundary interrupts before healing.
- [ ] Preserve actual bodily losses and prior world consequences when work stops. Actual movement, leaving reach, admitted incompatible physical work, incoming harm, zero food/energy, departure or death cancels recovery; an invalid command does not cancel it. There is no automatic restart or immunity while recovering. Talking and inspection remain available.

**Exit:** someone who survived a real encounter can choose one finite recovery activity and use the restored function afterward. The first result is not gated by CARE03's supplies/helpers or CARE04's illness. Existing scar treatment keeps its separate cost and effect.

## CARE02 — Readable care, life continuity and interruption

- [ ] Expose the actual action and current reason for refusal through ordinary camp/character interaction, keyboard use and the relevant actor choices. Explain the effect and time before starting, show progress and a clear Stop, and distinguish health recovery from injury treatment, scar treatment and energy-restoring Sleep. For ordinary camp health recovery, use current injury-modified duration and expenditure to refuse a predictably exhausted need; later changes still require interruption checks. Injury treatment follows its separately authored prerequisites rather than inheriting that food/energy gate. Routine self-care needs no extra confirmation dialog, invention or model reply.
- [ ] Preserve current observation boundaries: visible health is public in the inspected base world, while food/energy and private thoughts remain owner-scoped. A helper learns only the care facts the patient actually shares or the world permits; an offer, refusal or availability indicator cannot reveal a hidden diagnosis or another person's private meter.
- [ ] Keep exactly one active physical care activity per participant under ordinary action ownership. Choosing care while doing something else must use the existing interruption/replacement behavior. Reading or speaking alone does not cancel it. The current control holder, selected physical life, chosen camp where required, reach and bodily eligibility must still be valid when the effect completes.
- [ ] Reconcile Pause, disconnect, hidden-tab release, death, Continue, creator revival, current-format save/reopen and restored timelines for both injury state and treatment. Pausing preserves uncompleted work; player departure cancels active treatment under the selected departure law. Downtime grants no elapsed healing, and stale work for an old physical life cannot affect its successor. Preserve active work only where current participation and the actual save contract permit it. Validate the current format without legacy readers or conversion paths.
- [ ] Give a specific outcome for injury, hunger, exhaustion, movement, lost access, changed definition or unavailable service. Busy execution does not become fictional refusal, complete the treatment, fabricate a disease or authorize a paid retry. No hidden nearby-danger scan blocks care; physical danger remains capable of interrupting it.

**Exit:** the real person and body receive the correct consequence once, and the player can understand both success and stopping without consulting a separate administration interface.

## CARE03 — A useful field dressing and willing help

**Selected injury-care delivery, dependent on CARE06 and its authored treatment definitions.** A treatment binds an actual supported injury and a defined result. Compare its usefulness with walking back to a camp and with a self-sufficient outing; preserve a credible solo route and independently chosen help.

- [ ] Deliver the selected treatments through one shared exact-injury preparation/execution path, with the world profile's actual method, supplies, duration, eligibility and result. Distinguish immediate relief, stopping an ongoing effect, starting recovery and resolving an injury. A dressing does not clear a scalar or turn arbitrary health loss into a dressable wound. Show the selected injury, supply and patient before starting; a treatment without a useful supported result cannot consume material for fictitious progress.
- [ ] For assistance, obtain both participants' agreement to that patient, exact injury cohort, care activity and offered supply. Require both patient and helper to remain living, awake, present and capable within the authored reach; apply the selected method's actual need/interruption rules. Either can stop. A helper receives only the condition facts the patient explicitly shares for that treatment, never private meter values or a private reason for unavailability. Acceptance grants no inventory access, future touching permission, promise of repayment or authority to choose other work for the patient.
- [ ] Extend existing cooperation terms with patient-initiated care, intentional sharing of the selected condition facts and the exact method/cohort/maximum resource requirements. Helper-first invitations remain ordinary speech until the patient chooses that request. Bind the helper's own exact supplies at explicit treatment start; agreement alone cannot interrupt or reserve the patient. Add one patient participation marker linked to the performer's actual action, with no separate timer; start, stop, withdrawal, life change and restore validate/clean both directions through existing action/cooperation owners.
- [ ] Preserve the exact material owner, selected lot, custody and competing claims through existing inventory/action owners. Commit the bound material and injury transition together at the selected method's effect boundary. Cancellation, new harm, withdrawal, stale completion or simultaneous claims cannot spend twice, cure twice or substitute another injury/supply. A prior handover remains a real handover if subsequent care is declined.
- [ ] Apply treatment-specific interruption rules. Continuing symptoms that a method is explicitly intended to treat cannot accidentally make its own completion impossible; new disqualifying harm still has the authored consequence. Repeated or concurrent treatment cannot restart expiry, stack relief or accelerate recovery beyond the selected rules.
- [ ] Give assistance no automatic speed, healing, relationship or gratitude bonus. The helper contributes an actual item or the effort to apply it, and can independently decline or pursue another purpose. Qualify the interrupted and refused interaction as well as a successful shared recovery.

**Exit:** each selected injury has its promised useful response, and real self-care and willing assistance work through ordinary controls. A medical title or spoken claim grants no cure. Rescue/carrying, forced treatment and long-term patient administration remain separate capabilities.

## CARE04 — One distinct illness when it improves play

- [ ] Before selecting illness, name the wanted situation and the different choice it adds beyond ordinary damage recovery. Choose one authored cause, observable symptoms, uncertainty, consequence and useful response; current body/status support does not define them automatically.
- [ ] Specify what the patient knows, what an observer can see, what a claimed diagnosis establishes and what remains uncertain. State progression, cessation, resources and recovery explicitly; do not introduce automatic infection from every wound, random punishment for ordinary meals or a compulsory diagnosis minigame.
- [ ] Complete the selected illness journey, including doing nothing, a mistaken or ineffective response, a changed condition, death/absence boundaries and return to an activity the person values. Reuse the selected care owner where the behavior is actually shared; a generic health increase does not automatically cure the cause.

**Exit:** a particular condition supports worthwhile play with readable consequences. General anatomy, epidemiology, multiple simultaneous diseases and staffing remain unsupported unless separately selected through this owner and the relevant DG31 boundary.

## CARE05 — Complete gameplay and operating-cost qualification

- [ ] Exercise a real survived encounter, detailed injury, selected response, camp recovery and worthwhile subsequent activity using the offered clock and ordinary controls. Include several concurrent/repeated injuries, different severities and causes, no supplies, health loss from contact and needs, scar-only impairment, low food/energy, interrupted treatment and current-format restoration. Report fixtures, scripted browser checks and uncoached observation separately.
- [ ] Account for travel, human reading, any actual generation delay, treatment time and continuing food/energy use. Compare the result with current death/Continue and the earlier absence of ordinary healing. Do not claim this feature removes every incentive for deliberate death: the existing mortality law also refills needs and relocates the player. Any remaining incentive to die when needs reach zero remains an integrated pacing/recovery question under CE05/BW14; this proposal adopts no new death policy.
- [ ] Run the technical design's scale matrix for contact selection, unchanged-body reads, effect composition, due progression, actor-scoped paging, treatment discovery, persistence and growing resolved history. Record work visited, invalidations, allocations, latency and provider calls, distinguishing required measurements from passes. One person and one action do not bound concurrent patients or accumulated injury records. Use [native-work](../limits/native-work.md) and [persistence](../limits/persistence.md) controls; do not add a hidden injury/candidate cutoff, a paid medical tick or a treatment-specific total-history cap.
- [ ] Qualify independent resident camp recovery, finite field supplies and consenting/refusing/interrupted help for the selected release. An independently completed camp slice can be reported accurately before the whole release is complete. A future selected illness requires its own additional journey and does not hold this injury release open.
- [ ] Review whether recovery leaves time and resources for adventure, independent purposes and conversation. A modest prototype can establish the product evidence; no mandatory new analytics system or research study precedes it. Change pacing or optional scope if recovery becomes a chore, while preserving the selected death/protection rules and actual resource consequences.

**Evidence status:** this assignment supplies product design and source review only. All implementation, browser, live-character, gameplay and complete-cost qualification above remains open. Existing [first-threat evidence](https://github.com/Macrofold/OpenLegend/blob/0a3ab79b7a698a7f1941dc23722f89220d1ba425/docs/verification/first-threat-encounter.md) does not qualify these new activities.

## CARE06 — Individual persistent injuries and shared functional effects

- [ ] Implement the technical contract's individual injury records, exact body/life and definition references, severity, progression and treatment state. There is no aggregate injury quantity, per-region capacity or character injury-count cap; a kidney injury need not occupy a torso slot. Repeated injuries follow the explicit occurrence/stacking rules without silently deleting older conditions.
- [ ] Keep one injury mutation owner for creation, transitions, treatment, resolution and lifecycle cleanup. Compose functional effects through the existing owning consumers for movement, finite physical work, active energy expenditure and health-recovery work; player input, NPC choices and rule-controlled animal responses cannot use different copies of the same rule. Derived summaries/indexes are not writable authority.
- [ ] Reuse the existing structurally shared record collection for status effects and changed-key persistence across current callers; ordinary energy/sleep updates must not copy or enumerate all injuries. Use semantic injury dependencies for derived effects and the technical participation-time anchors for progression; no per-injury elapsed update on every interval.
- [ ] Advance only active due processes through existing simulation-time work, with exact endpoint ordering and meaningful change events. Static permanent injuries and already resolved history require no periodic work. Rebuild derived membership/deadline/effect views from canonical current state on restore; no all-actor or lifetime-injury scan on every tick/read.
- [ ] Keep fictional injury catalogs, selection tables, severity tuning, duration, effect values and terminology world-owned. Exercise a materially different compatible body/world through the same generic record/effect machinery, without universal human organs, food or healing assumptions.

**Exit:** independent injuries survive current-format save/reopen and affect every selected real consumer correctly; treatment and resolution remove only their own contributions. The base profile is one authored reality, not engine biology.

## CARE07 — Harm provenance, location and injury selection

The [fitted combat trial](combat-and-threat-responses.md#physical-combat-contact-delivery)
records a wound from an actual fitted arrow or punch before applying health loss.
Active wounds have individual identities and appear in the affected player's
Character view. The person puncture trial selects bleeding from actual fitted
penetration and offers Apply pressure and Dress wound. A dressing holds one
accessible prepared fiber and spends it only on successful completion. Its
bleeding and course clocks stop during protected absence. Other fitted wounds
still use the initial regional recovery and impairment profile.

The installed world sets the fraction of a wound’s penalty that remains while
dressed. Movement and exertion share that calculation, with their own authored
caps. The Base fraction is one half. Signed play on the revised policy completed
pressure and dressing. On the same flat route, a fresh lower-leg puncture
reduced walking speed to 72% of healthy speed. Pressure stopped the bleeding
at the same speed, and dressing raised walking speed to 86%. Periodic damage
needs an authored cause before it can interrupt care as trauma. Include burning
in the native harm-source check below. [Leg treatment evidence](../verification/combat-and-threat-responses.md#lower-leg-impairment-and-treatment)

Pressure and dressing completed on the same fitted head wound after a Rust-only
restart. A new matching request reused the pending dressing action, which spent
one prepared fiber at completion. Packaged Character also completed both
actions with Tab and Enter. Remote pointer attempts sent no requests, so
hands-on pointer activation remains open. [Treatment evidence](../verification/combat-and-threat-responses.md#november-29--fitted-knife-and-puncture-treatment)

A separate signed lower-leg check restarted Rust after dressing completed. The same wound ID and revision reopened dressed and nonbleeding, with the consumed fiber still deducted. The temporary wearable trial verified full healing after signed treatment and restart. Packaged Character completed pressure and dressing on a second torso wound, then showed the same healing wound and supply debit after the server reopened. [Lower-leg reopening](../verification/combat-and-threat-responses.md#a-dressed-lower-leg-wound-reopened-with-its-supply-debit) · [Wearable wound care](../verification/combat-and-threat-responses.md#temporary-fitted-torso-plate-and-care)

**Experiment:** Qualify the puncture lifecycle and treatment independently of
new strike and material rules. Compare the same signed combat and rest scenario
with and without the selected puncture profile, preserving equivalent input and
reporting expected changes to saved randomness. Include repeated same-region
hits, a clot during dressing, interruption, missing and reserved stock, protected
absence, save/reopen, and a long wounded-actor run on the managed worker. Record
actor endpoint and projection cost, exact resources, and continuity of permitted
cognition evidence. Typed shared status storage, historical outcomes, the other
care families, assistance, and resident decisions remain open below.

- [ ] Feed actual post-protection harmful outcomes into the shared injury resolver once. Bind source occurrence, affected physical life, applied damage, supported attack/cause semantics and available contact-location precision before recording. Preview, misses, fully absorbed impacts, narration and repeated receipt recovery cannot create wounds. Include a stopped projectile that transmits blunt harm.
- [ ] Select only compatible injuries/severities from the installed body's authored candidates using saved deterministic randomness where selected. Unknown/coarse location stays explicitly coarse; it cannot be relabeled an exact kidney strike. The independent coarse care delivery uses the existing aim controls.
- [ ] Cover ordinary/manual/NPC melee, targeted/point projectile collision and the profile's other selected native harm sources through their shared mutation owners. Continuing injury effects and generic health loss do not recursively generate injuries unless an explicit supported cause says so. Preserve current attribution and player/NPC authority rules.
- [ ] Consume [physical combat injury evidence](../features/physical-combat/injuries.md) for arrows and melee as those delivery stages become available. Carry the measured region, side and material outcome into the same persistent injury and treatment path. Qualify the later organ stage separately.

**Exit:** the same actual harm yields the same valid result across callers, batching and save/replay boundaries, with honest source/location detail and no duplicate damage.

## CARE08 — Current injury inspection, personal evidence and choices

- [ ] Expose each permitted injury's name, meaningful severity/effect, actual recovery state and supported response through existing Character/body/action surfaces. Use progressive disclosure and actor-scoped pages for long lists; no injury bar, HUD wall of icons or forced repeated inspection clicks. Hidden/unknown fields and unavailable reads remain distinguishable from no injuries.
- [ ] Reuse the same permitted structured projection for player controls, NPC context, native action availability and deterministic wording. The patient receives the profile's selected bodily knowledge; other people receive only permitted observation, testimony or explicit treatment disclosure. Options, counts, search, refusal and stale acknowledgements cannot leak another person's hidden condition.
- [ ] Record actual onset, changed consequence, treatment and resolution through existing scoped event/experience owners with exact permitted causes and effects. Felt contact does not reveal an unseen attacker. Physical injury state survives forgetting; healing does not erase retained history. Beliefs, speech and medical claims never create an injury, diagnosis or cure.
- [ ] Let current functional limitations and meaningful new events inform existing choice preparation and reaction intake. Preserve independent refusal, ordinary conversation and alternative roles; do not force healing, gratitude or a new goal. No per-injury model tick, diagnostic oracle or separate medical memory store.

**Exit:** people can understand and act on their own injuries, offer or refuse real help, and remember actual consequences without omniscience or obligatory medical administration.
