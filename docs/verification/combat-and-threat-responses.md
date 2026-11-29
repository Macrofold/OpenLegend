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
