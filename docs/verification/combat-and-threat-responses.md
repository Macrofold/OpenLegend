# Combat and threat-response qualification

The [combat tracker](../maintainers/combat-and-threat-responses.md) owns unfinished acceptance; the [technical design](../projects/combat-and-threat-responses-tech-design.md) owns accepted contracts. Filed observations qualify their recorded revisions/workloads only.

## Relevant evidence

- [Contact, personal evidence and choice foundations](combat-and-threat-responses/2026/2026-10-24-contact-evidence-and-choice-foundations.md).
- [Ada choice/reaction investigation and original cost reconciliation](combat-and-threat-responses/2026/2026-10-24-ada-choice-and-reaction-investigation.md): includes failed independent-choice results and the disposition against unchanged repeats. Native checks do not replace those results.
- [Animal movement and flight](combat-and-threat-responses/2026/2026-10-24-animal-movement-and-flight.md).
- [Player controls and permitted decisions](combat-and-threat-responses/2026/2026-10-24-player-controls-and-permitted-decisions.md) and [control/continuation review](combat-and-threat-responses/2026/2026-10-24-control-and-continuation-review.md).
- [Live reaction, provider failure and prey comparison](combat-and-threat-responses/2026/2026-10-24-live-reaction-and-prey-comparison.md).
- [Navigation, alarm-density and population measurements](../benchmarks/combat-and-threat-responses/README.md): failed measurements and exploratory admission retain their original dispositions; they are not capacity passes.

Browse [2026 records](combat-and-threat-responses/2026/) by question. Real spending remains attributed to each original scope; do not add overlapping cumulative totals.

## November 28 — Contact and pose reference cases

Untimed design comparison for [CTR11](../maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery). A point and a unit sphere travel in parallel at four units per unit interval. With tolerance 1/128 and clearance one quarter of that tolerance, the midpoint rule in `d6cc5153c` reported contact. At three quarters it reported a miss after 2,047 interval checks using the sum of the two speeds as the closure bound. Subtracting velocities gave one constant-distance check and a miss in both cases. Across a stationary unit sphere, the path from (−2, y) to (2, y) missed at y = 1.001, grazed at t = 0.5 for y = 1, and entered at t ≈ 0.391028 for y = 0.9. Splitting travel at 0.2, 0.39, 0.45 and 0.55 preserved all three outcomes.

For an interrupted animation blend with frozen source 0, moving destination 2 + t and transition weight t², a viewer joining at t = 0.5 initially matched. Restarting the blend there gave 1.15625 at t = 0.75. Keeping the original source and phase reproduced the continuous viewer's 1.546875. These are shape and pose calculations. Packaged alignment, NPC responses and Rust server cost require their separate qualification.

### First fitted contact in the packaged Main world

Mac arm64 Development package at `4005fcb91` and Rust at `7e1f9212a` opened the same selected artwork release in a disposable Main world. The package showed the actual Ada mesh, the bow practice mark and Mike's opening bow and six arrows. Rust published 40 fitted spheres for Ada and 41 for the woodland doe, including the doe's running clip when in direct sight.

A signed deliberate release aimed at a point on Ada's fitted head, using a current visible pose reference. It spent one arrow and reduced health from 100 to 82. The private saved wound recorded `head`, a local impact point and 0.193 m of travel inside the winning game shape. The packaged Character panel reflected the health loss, and reopening the Rust server retained the same wound. The shot used the signed game API. Native pointer initiation and live display of the active wound remained unverified in this pass.

Ada's fitted punch reached its active window in that build but passed beside Mara. In the exact exported clip the right fist traveled largely along −X while a body with heading zero attacks along +Z. The later build rotates this selected model and its fit together. Qualification needs a repeated hit in clear forward reach and a deliberate miss, plus the moving, guard and duck checks in [CTR11–CTR13](../maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery).

### Repeated contact after the facing correction

The Mac arm64 Development package at `12b297957` and Rust release at `af9d1bc91` used byte-identical Ada and woodland doe exports. The package reopened the saved Main world after a Rust restart. The arrow and punch outcomes remained in the saved event history. Type checking, authored configuration checks, and the Rust and Unreal builds passed.

| Case                     | Result through the signed live world                                                                                                                                                                         |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Deliberate arrow in Main | A selected fitted head point caused one hit, spent one of six arrows and reduced Ada's health from 100 to 82. Packaged Character showed 82 before the restart.                                               |
| Held wooden shield       | One committed arrow stopped on fitted `guard-27`. The shield prevented 18 damage, health stayed 100, and no wound appeared. Unreal received the visible held-guard pose with the additional shield surfaces. |
| Uncovered lower leg      | Another fitted shot reduced health from 100 to 84 and presented **Injured right lower leg** to Ada.                                                                                                          |
| Late duck                | Ada started lowering 0.749 game seconds before contact. The arrow still reached her head, reduced health from 100 to 83, and presented **Head injury**. Her private pose advanced through the lowering clip. |
| Punch in reach           | The corrected fitted right hand hit Mara once. Health fell from 100 to 95.                                                                                                                                   |
| Step out of the punch    | Mike moved two metres during Ada's windup and kept all 100 health.                                                                                                                                           |

Combat actions in this record came through the signed game API. The package verified entry, its live scene and health, ammunition display, and reopening. A trial click intended as a melee attack instead submitted movement. Native end-to-end attack input, frame-level fitted alignment, a successful early duck, supported weapon sweeps and matched managed-worker cost and cognition runs remain open in the [combat tracker](../maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery).

### Running doe pose publication

On Rust `af9d1bc91`, a signed bow shot hit a woodland doe's fitted lower torso. The doe ran on a straight lane and took 15 damage. The signed player view published 30.08 game seconds of continuous witnessed movement before the doe left sight. During that run, the fitted pose appeared once at its latest measured point, with no interval for aiming at the doe while Unreal displayed an earlier point along its path.

On Rust `40fb089e3`, a separate signed arrow passed near a visible woodland doe without harm and the doe ran. Nine published fitted intervals lasted at least one game second. Each fit ended at the exact end time of its witnessed path, and the longest sample included three interior animation breakpoints. The pose disappeared with the contact when sight was lost. The existing `12b297957` package reconnected to its saved world after the Rust restart and signed into Main through the same relay. The interval evidence came from the signed server view. This run did not establish frame-by-frame alignment in Unreal or compare server cost on an identical route.

In a separate packaged Unreal session, the signed event stream carried 12 distinct running intervals of at least one game second for visible woodland doe contacts. Each interval included the doe’s 41 fitted shapes. This confirms delivery to the packaged client. Frame-by-frame alignment in Unreal and matched managed-worker cost remain open.

## November 29 — Fitted knife and puncture treatment

The Mac Development package at `451477d03` built, including the selected Ada knife and shield and the woodland doe. Its fitted exports matched the prepared Main world byte for byte. The TypeScript production build, type and authored configuration checks passed. A signed head shot in Rust `1000dd6b4` hit `head-2`, entered 0.192 metres of fitted tissue and reduced Ada’s displayed health from 100 to 82. The private wound offered pressure and a dressing. Both the original pressure receipt and a new matching request returned the same running action.

This first candidate failed two play checks. Starting the knife from one metre away walked Ada almost to Mike’s exact position. The active fitted knife cue was present, but no hit reached him. The first pressure completion stopped the Rust process with an invariant error. These are separate failures from the earlier packaged play results.

The repaired Rust build at `68f1fa6f5` reopened the same world using the existing relay and package. The saved head wound retained its ID and fresh state. Taking control canceled the previous treatment, so the controller reissued pressure against that wound. It completed with revision 2, no bleeding and the same four prepared fibers. Both a receipt replay and a new matching request returned the same running action. A separate defect still refused dressing at that point despite the enabled offer and available material.

After a Rust-only rebuild and restart with the dressing fix, the same full Main save reopened. Through the signed game API, Ada’s head wound `wound-34394` advanced from stable revision 2 to dressed revision 3 and remained nonbleeding. Dressing used action `action-113674`. A fresh matching request returned that same running action. Prepared fiber stayed at four while the work was pending and dropped to three on completion. Managed-worker cost remains unmeasured.

In a separate full Main opening with the local player bound to Ada, a signed shot created `wound-15973`. The same Unreal package showed the head injury and both treatment controls. Tab and Enter started each treatment from Character. Pressure stopped the bleeding. Dressing showed progress, then the button disappeared and the inventory count changed from four to three. The relay recorded both accepted treatment commands. Remote pointer attempts sent no commands. Native pointer activation still needs a hands-on check.

From the same one-metre starting gap as the initial miss, the fitted knife now dealt one hit for eight damage (`action-51032`, health 100 to 92). A separate ordinary step away was too late and still took the hit. When Mike used Evade during the windup (`action-71836`), he reached his clear destination with the same health, 76. Ada’s cue during that missed swing (`action-71817`) used the confirmed knife attachment and the package’s fitted digest. These physical outcomes were collected through the signed game interface.

In a separate fresh opening, the 8.6-metre fitted shot `projectile-24098` triggered Ada’s duck and still hit the head for 14 damage. Two other arcs missed without triggering a duck. A duck that clears an otherwise hitting flight remains unverified. Two earlier releases in the same setup were refused while the script waited for spread to settle. Waiting for the explicit **Aim ready** state and its enabled **Shoot** control produced the recorded flights.

The latest shield attempt showed the active guard on Ada’s own view. Mike’s view lost Ada before it showed the raised shield, so no arrow was released. This run adds no evidence for a glancing shield contact. The earlier recorded shield block still stands.

## November 29 — Combat review and save reopening

The Rust release build, TypeScript type and configuration checks, and browser production build passed. A fresh full Main export used the authored dressing policy and the existing fitted art. The Mac Development package at `451477d03` was reused through the same relay.

- Signed play in Main confirmed that Ada’s utility knife dealt eight damage and her own active cue included the exact knife. Mike could still see Ada as an ordinary contact without receiving her fitted shapes. During a separate active swing, a second attack was refused. Cancel and, in a separate attempt, starting a walk both kept the recovery in force. A new attack succeeded after recovery in each case.
- Four deliberate point shots with an ordinary body sight reference dealt damage. The first three left Ada at 48 health. A Rust-only restart restored that health, the actors’ positions, and Mike’s recorded 52 health. The fourth shot then reduced Ada’s health to 30. None of these four contacts made a fresh wound.
- The reused Unreal package signed in to the reopened world. Its HUD and Character panel showed Mike’s saved health, knife, bow and remaining two arrows. Closing Character and pressing 2 opened the Field bow panel. Shot and strike outcomes above came from the signed game interface.
- A separate fresh Main opening provided an unhurt Ada for the care check. A deliberate shot produced `wound-4633` and dropped her health from 100 to 84. Through the signed game interface, pressure and dressing advanced the same wound from fresh revision 1 to dressed revision 3. The dressing consumed one of four prepared fibers on completion. This head wound establishes the care lifecycle with the new authored policy. A live before/after impairment comparison needs a limb wound.

During a long idle interval, PostgreSQL timed out while writing two geometry rows. Shutdown later reported that the simulation writer was busy. The already committed world reopened with the recorded combat progress. The exact wall/body ordering at almost identical contact times, full native attack input, fitted sight and animation alignment, and managed cost and cognition comparisons remain open. [Combat tracker](../maintainers/combat-and-threat-responses.md#physical-combat-contact-delivery) · [Save timeout tracker](../maintainers/save-and-load.md#sl09--continuation-recovery-and-performance-qualification)
