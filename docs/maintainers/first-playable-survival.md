# First-playable survival, materials and useful making

**Core survival and making are implemented. Multi-day human food pacing (SV11), combined qualification and player evidence remain open.** [Feature specification](../projects/first-playable-survival-feature-spec.md), [technical design](../projects/first-playable-survival-tech-design.md) and [world profile](../worlds/base/first-playable-survival.md) settle the selected scope. Unchecked work and acceptance below remain open. [FPV](first-playable-validation.md) coordinates the complete game; this tracker does not replace SH construction, roaming danger, people/cooperation or existing invention/provider delivery.

The selected slices intersect ND06/DG19 (finite resources), ND07/DG13 (camp material foundation) and ND11/DG07 (recovery). Broader renewal/preservation, institutions, industrial crafting and afterlife remain separate. No remaining within-scope design choice is deferred to the implementer; exact values live in the world profile and [limits](../limits/first-playable-survival.md). If real integration contradicts those choices, resolve and document it rather than silently inventing a fallback.

## SV01 — Compile the selected natural-material opening

**Dependencies:** integrated configuration compiler/registry and shared opening geography. **Owners:** world-owned `resources.yaml`, `recipes.yaml`, existing `world.ts`/Main opening/initialization, body/attribute initialization and opening-readiness checks.

- [x] Compile source/item records and exact opening anchors/offsets through the existing config generation/check workflow. Refuse invalid identities, unsupported kinds, missing dependencies and impossible placements before publication.
- [x] The initial bare-hand opening replaced the old player kit and retained full Food/Energy/Health, source-bearing elementary knowledge and other people’s stock. Fresh Main now uses the [authored starting kit](../worlds/base/playable-openings.md#survival-first-arrival).
- [x] Supply the exact finite resource table, including near edible berries, noncircular flint/stone/fiber/wood/poles and loose bone for optional peaceful fishing. Preserve all twelve existing woodland patch identities and derive a once-per-origin stock report: selected table plus those patches totals 332 berries, 408 raw fibers, 238 branches and 218 stones, with other stock categories reported separately.
- [x] Populate the isolated candidate's actual native definitions and finite source entities before source-dependent recipe-family admission; then install initial knowledge. Prove the new pole-hook candidate succeeds only with its real source and that missing-source refusal is preserved without dummy resources.
- [x] Reuse actual support, whole-body clearance, route and gather admission to prove near first food and required bootstrap sources in the prepared candidate. Required deferred path preparation must finish; incomplete is not ready.
- [x] Preserve exact seed/identity and all other Main/custom/solo choices; restoration never reseeds or grants the new kit/knowledge.

The selected finite sources, one-unit bare-hand collection, tools, material
permissions, fire and complete known catalogue are installed in ordinary Main.
The connected empty-handed food → tools → enclosure/roof → hearth/basket → meal
journey passes checkpoint restoration without supplied stock. The isolated source
and missing-source checks remain documented in [source evidence](../verification/first-playable-world/2026/2026-10-24-manufacture-and-material-authority.md#gathering-policy-and-prepared-finite-sources);
[complete Main evidence](../verification/first-playable-world/2026/2026-10-24-residents-and-cooperation.md#complete-main-and-personal-agreement-integration)
qualifies the connected route. Remaining qualification is listed below.

**Exit:** a named fresh Main contains the authored kit, full starting meters and the expected stock and scenarios. Two lawful routes to a first meal and a bare-hand tool/fire chain remain viable after loss of the kit, without NPC help, providers or privileged commands. This does not prove player enjoyment or night danger.

## SV02 — Normalize manufacture at its existing authority owner

Installed family methods and trusted finite transformations share ordered exact outputs, retained-tool bindings and the existing native craft action. A contrasting clockwork method keeps its cutter, spends one mineral chunk and produces two pieces in 75 seconds; multiple outputs, held-tool removal refusal, cancellation and active/completed PostgreSQL continuation pass focused checks. Offers and execution reject overlapping last units and excessive physical-result records before spending. The natural material catalogue and actual structural/basket consumers are installed. Connected empty-handed camp/fire/basket/meal and browser food/crafting checks pass; remaining loss, combined custody/lifecycle and larger-workload qualification stay open. [Evidence](../verification/first-playable-world/2026/2026-10-24-manufacture-and-material-authority.md#shared-manufacture).

**Dependencies:** integrated definition compilation; SV01 authored schemas. **Owners:** `invention-families.ts`, `declarations.ts`, types/current validators, `kernel.ts`, resource claims, exact recipe knowledge and current consumers.

- [x] Replace the single-output manufacturing representation with ordered pinned output ports and optional exact retained-tool roles; use the same normalized record for authored fixed transforms and existing family candidates.
- [x] Add the trusted finite fixed-transform compiler with the specified envelope. Player generation cannot choose arbitrary native outputs or new effects through it.
- [x] Route former fiber/cord preparation through the same installed-known-recipe/manufacture owner. Update all commands, action declarations, schemas, offering/binding, native activities, records and saved validation together; remove old hardcoded preparation/compatibility paths.
- [x] Preserve existing invention provenance, exact compiler dependencies, one generated output, actor knowledge, cost points and material interfaces. No recipe installation/learning creates goods.
- [x] Enforce all-or-nothing input debit/output publication at their selected boundaries; reserve kept tools and release every terminal claim. Preflight bounded representation and exact assignment before spending.
- [x] Qualify an unlike mineral/cutter transform through ordinary consumers, plus changed dependency, overlapping held/spent units, malformed saved meaning and first-output-success/second-output-failure atomicity. [Current manufacture checks](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#survival-growth-and-restored-construction--october-22) include a valid first port rejected with an oversized second port before any debit or goods.

**Exit:** one semantic manufacture owner supports existing recipes and selected multi-output/tool transformations, with no lost output, duplicate debit, invented private knowledge or old-format fallback. Existing one-output recipe consumers remain correct under the new current format.

## SV03 — Deliver all elementary and construction-component recipes

Known tools, individual structural parts, gate/runner materials and the open
basket are installed through the existing manufacture and construction owners.
The complete empty-handed camp journey uses their real outputs and source-derived
permissions; the smaller layout reuses those materials. [Connected evidence](../verification/first-playable-world/2026/2026-10-24-residents-and-cooperation.md#complete-main-and-personal-agreement-integration)
retains the natural run and distinguishes earlier supplied-stock specimens.

**Dependencies:** SV02; SH's selected output definitions/condition/placement contracts. **Owners:** `recipes.yaml`, existing world recipe-family adapters, normalized item output owner and actual construction definitions.

- [x] Implement every exact known row in the world profile, including retained hammer/cutter, clubs, efficient gathering tools, pouch/basket, existing shield/river line and all posts/panels/gate/rails/mat. Tall `camp_gate_post` uses one pole, retained cutter and 90 game seconds with no usable offcut; `woven_gate_parking_panel` uses the ordinary panel's material/work recipe with its exact windowed output definition.
- [x] Compile structural outputs against their exact SH definitions; preserve individual object identities, dimensions, condition, moisture and supported containment. Do not create a second structural schema in the recipe file.
      The known open basket now compiles through the existing family and is made by
      ordinary learned crafting with six fibers, three cords and 216 game seconds.
      Native put/take and exact PostgreSQL restoration pass. SH's rim/exposure and
      custody consumer is connected; genuinely independent invention and the remaining
      combined storage/weather/loss cases below remain open.

- [x] Compile the known camp basket's exact `parameters.contentsExposureProfile` pin through the existing woven-container family, with SH's open-single-level profile installed first. Preserve capacity24/empty load2/work216; the pouch omits the field.
- [ ] Complete the combined known/genuinely invented profile-selection, unsupported-profile refusal, generated identity/digest, save-validation and wet-fiber-storage qualification under SH without post-compile mutation.
- [x] Record all actual outputs, including only the allowed post offcuts, through named ports and existing occurrence/lineage owners. Later fire/fabrication steps bind the selected output, not an arbitrary returned item.
- [x] Qualify losing all tools, one-unit reserved tools, accessible nested cutter, inaccessible/private cutter, last input race, interruption, definition change and actual secondary-output use. Existing loss/tool evidence and the [current manufacture checks](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#survival-growth-and-restored-construction--october-22) cover these mechanisms; independent usefulness remains SV07/SV10.
      The complete ordinary Main four-metre material, enclosure, canopy, hearth, basket and chosen meal journey passes ordinary checkpoint restoration with no supplied tools/materials. A smaller enclosure reuses those materials and passes native construction and both-sided gate use. Combined loss/weather cases and browser completion remain open; see the [combined evidence](../verification/first-playable-world/2026/2026-10-24-residents-and-cooperation.md#complete-main-and-personal-agreement-integration).

- [x] Produce the complete natural 4 m × 4 m enclosure plus roof material set from actual source stock; check five short/three tall gate posts, six ordinary/one access panel, 30 poles/94 fibers/26 derived cords and five usable wood offcuts before utility kit. The smaller enclosure has three short/three gate posts, four ordinary/one access panel and three offcuts; SH verifies actual standing passage and both-sided handle reach.

**Exit:** every selected recipe has usable ordinary output and truthful costs; zero circular bootstrap prerequisites; structural products are accepted by SH's real build owner. A recipe-only fixture does not close construction, browser or live invention acceptance.

## SV04 — Lay, fuel and light a personally made hearth

The prepared configuration now installs the real pinned hearth definition. Exact
circular support/headroom and existing approach queries, malformed-material
refusal and PostgreSQL definition continuation pass focused checks. Native placement, exact stone holds/cancellation, timed cold-fire creation and
receipt-only atomic publication pass a scoped empty-handed source → hearth → fuel
and light route, including current PostgreSQL unfinished/completed work. Changed
rights/world/life/definition, actual occupant arrival and competing placement
checks pass. Ordinary Build placement, selected-ground actions and character/planning options
are connected. Focused server/PostgreSQL and actual browser controls, permission
refresh, pause/resume and unknown-receipt recovery pass. Deferred walking preview
uses the existing navigation worker and rejects changed geometry. Remaining combined qualification remains open.
[Evidence](../verification/first-playable-world/2026/2026-10-24-hearth-and-finite-work.md#hearth-definition-and-geometry-foundation).

If a selected hearth definition disappears during refresh, its draft stays
unavailable until the player chooses again. It cannot silently select another
definition or keep obsolete placement controls. Actual production-browser removal and explicit replacement selection pass, as do placement refresh and native sleep/wake refusal and recovery.

**Dependencies:** SV01/SV02, integrated ordinary place permissions. **Owners:** typed native `place-hearth` command, existing approach/spatial/action/custody/heat/body-rest and command durability owners.

- [x] Register world-driven hearth definition and shared read-only footprint/support/stance/permission evaluator; expose exact ordinary ground preview without coordinate entry.
- [x] Reserve four stones, approach, perform work, and atomically revalidate/debit/create one cold zero-fuel fire at completion. Use the existing construction permission's `place-hearth` discriminant with exact site/stone origins/actor/life and non-assembly fire identity; persist gameplay, required exact grant updates and original receipt together before publication. Cancellation/final refusal returns the hold with no debit or entity.
- [x] Reuse existing fuel, tinder/drill, cooking, light and rest eligibility. No free fuel, duplicated inventory fire item, automatic relight, fear effect or hearth reclaim route.
- [ ] Qualify real creation plus blocked stance, water, slope/height, overhead obstacle, wall reach, occupant arrival, concurrent fire, changed permission/life/definition and duplicate completion.
- [x] Reopen partial work and completed fire through current-format PostgreSQL persistence, then continue once without new stock or a second hearth.

**Exit:** an empty-handed player can build and light a fire using actual materials and ordinary controls. Material/identity/geometry rules hold at cancellation, failure, death and restore.

## SV05 — Make familiar methods and their costs discoverable

The prepared catalogue now installs purpose groups from the compiled activities
configuration. Known-method projection, character parameter labels and current
PostgreSQL restoration agree; an empty inventory retains all personally known
methods, with exact costs and a reachable native missing-input refusal. Ordinary
browser filtering, empty-search recovery, nested native refusal, narrow keyboard
use and an eighty-character unbroken method name with doubled body/caption text
pass without horizontal overflow. Final lifecycle/scale and independent behavior
qualification remain open. [Evidence](../verification/first-playable-world/2026/2026-10-24-hearth-and-finite-work.md#grouped-known-method-catalogue).

Sequence previews and shared recipe details sum all roles consuming the same
material. The actual native preview reports eight required fibers for two batches
of a two-plus-two-fiber method; recipe details report four per batch against three
held. Craft and invention summaries consume those same totals. The sequence shares
one current inventory calculation. Browser rendering remains part of final qualification.

**Dependencies:** SV02/SV03/SV04; existing ordinary action, inventory, Create and record-learning surfaces. **Owners:** current action metadata/preview, server permitted views, client existing craft/action components, NPC offered actions and freeform binding.

- [x] Show known elementary methods even with an empty inventory, with useful category/search, exact inputs/tool/output/time and reachable unavailable reasons. Never expose unknown recipes or hidden resource coordinates.
- [x] Derive all descriptions, numerical facts, labels and supported choices from the same installed world definitions. Update player/NPC/schema/prompt/learning consumers together.
- [x] Preserve World method/Authored method, personally learned record, admitted live invention, physical product and installed structure distinctions; do not label a field-sling record as an invention.
- [ ] Qualify long names, multiple compatible tools, inaccessible stock, stale reads, empty/unknown/incomplete results, keyboard/narrow layouts and current control/permission replacement.

**Exit:** the actual ordinary UI and NPC offer caller expose the same correct choices as execution, without secret prompts, unauthorized stock or UI-only successes. No scripted NPC teaching/help is installed.

## SV06 — Choose finite batches without repetitive clicking

**Stand-alone Rust gap.** Single actions are available. Restore the signed repeat-work catalogue, preview and start path for gathering, crafting and meals, including Stop and saved continuation. The earlier acceptance below applies to Main's existing game.

The prepared world now installs its count/wording policy from `activities.yaml`.
A native compiler produces at most sixteen ordinary steps in the existing
executor, preserving recipe/source/tool meaning without reserving future stock.
Focused two-batch manufacture, exact carried-tool loss despite a spare, current
PostgreSQL remaining-step continuation and malformed requirement checks pass.
Ordinary repeat preview/commands and the action form are implemented. Focused
scoped server commands, busy enqueue, Stop after debit and durable replay pass;
ordinary browser count/Start/Stop and narrow/keyboard checks pass. Exactly one
kept hammer survives current PostgreSQL continuation; source collection-time and
reviewed-tool changes block further work without substitution. Deliberate meals
are connected through native Eat, scoped review and ordinary Inventory controls,
with actual counts and focused PostgreSQL/intervention evidence. Remaining
lifecycle/scale and independent-character cases and integrated qualification remain open.
Configured character/typed request routes use the same compiler; fixture-provider
parameter selection and actual typed grounding pass without establishing model
quality. Gathering now offers explicit hands or one exact carried tool.

**Dependencies:** SV05 and existing bounded activity/receipt execution. **Owners:** installed request descriptor, native repeat controls, client batch form and NPC selected requests.

- [x] Offer explicit 1–16 repetitions with default one; show batch meaning, real aggregate known costs and potential collection yield from exact definitions.
- [x] Offer a deliberate meal quantity from one selected edible definition and permitted own-stock scope, using that same 1–16 bound. Suggest the amount for the current deficit, preview clamped Food/waste, explain full/busy/ineligible states and obtain the ordinary current-work replacement choice before Start. Each unit uses native Eat; stop at full or a normal blocker without food substitution, future hunger watching or a new learned routine.
- [x] Dispatch one current native action at a time; rebind available inputs/tools and checks for every subsequent batch. Future steps claim/spend nothing early.
- [x] Stop on a failed/refused/interrupted native step; preserve completed goods, consumed inputs and remaining count. Do not choose another source/tool, reroll a result or repeat beyond the requested count.
- [x] Qualify Stop during cost-bearing manufacture, a source depleted midway, tool loss between batches, pause/save/reopen, restore fencing, death and caller disconnection. Use actual output ports, not a one-output shortcut. For meals include five berries from Food 10, clipped final nutrition, already full, independent fill between units, partial stock exhaustion, busy work, changed food/diet, exact receipt recovery and no automatic restart. [Current finite-work checks](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#finite-work-and-cooperation-restoration--october-22) complete the source competition, multi-output, death and disconnection cases; reuse the prior meal/tool/receipt evidence.

**Exit:** batching reduces input repetition while preserving finite chosen intent, accounting and intervention. No automatic survival routine, another actor's acceptance or fabricated learned activity is installed.

## SV07 — Preserve ordinary rewards and demonstrate useful invention

**Dependencies:** SV03/SV05/SV06, existing INV/AV01/AV05 owners, integrated usable prey/danger and actual provider readiness for the separately authorized live portion.

- [x] Retain real Lookout/Workshop identity, finite supplies, discoverable directions, physical method record and source-bearing learning. Taking/removing items affects the next visitor.
- [x] Complete a peaceful food route from loose bone to line, actual cast/catch, real lit fire and cooked meal; retain honest missed/exhausted alternatives.
- [ ] Use the known club/shield and later spear/sling through actual equipment/action consumers; compare useful properties and costs rather than a universal item score.
- [ ] Demonstrate one genuinely proposed supported invention from a meaningful player problem, then ordinary material acquisition, manufacture, use and later meaningful reuse. The existing ranged-family hunting hypothesis is eligible without a new family or granted record. Compare the best actually known alternative, generation/read/travel/material/work cost and actual remaining need; a token branch-yield gain or two nominal invocations cannot qualify. Record exact proposal/origin/cost/evidence; no canned answer or fixture substitution qualifies live invention.
- [ ] Distinguish delivered mechanics, engineer-assessed usefulness and uncoached preference. Show the known route when generation is unavailable; no automatic paid invention retry.

The retained earned camp now completes loose bone → known River line → a missed
cast → an actual fish → the earned hearth → cooked meal, without supplied stock
or combat. Cold current-format validation passes. This controlled native route
retains the miss and does not establish uncoached discovery or preference.
[Evidence](../verification/first-playable-world/2026/2026-10-24-construction-and-movement-review.md#peaceful-food-continuation--october-21).

**Exit:** ordinary and invented routes both have useful actual outcomes, truthful separate provenance and a reason to use their results again. Required independent character consequences remain with the people/FPV owners.

## SV08 — Continue after early death, loss and depletion

**Dependencies:** SV01/SV04; current death/corpse/scar owner; integrated explicit fresh-world creation/control UI.

- [x] Include real unowned cold public rest hearths without a free kit; give only source-bearing authored wayfinding, not fake visits or remote vision.
- [x] Qualify death before any player hearth, Continue at a real public hearth, half-type retained/lost custody, actual own-corpse pickup/replay, and replacement tools from gathered stock. The current PostgreSQL save/restore preserves life 1, exact quantities/origins and the empty old corpse; the passing E18/E23 provider fixtures reject a delayed action after physical-life change. [Recovery evidence](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#bare-hand-recovery-and-food-source-review--october-22).
- [x] Obtain scar treatment fiber through the bare-hand route and treat through the existing owner. The actual empty-handed Main recovery gathers and cleans new fiber after loss, walks to a public hearth, spends the real material and removes the scar; no supplied tool or fiber. [Recovery evidence](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#bare-hand-recovery-and-food-source-review--october-22).
- [x] Deplete the ordinary nearby berry bush through chosen bare-hand batches, refuse a further gather without spending, then gather from an actually visible remaining thicket. This is local depletion, not full-world exhaustion. [Evidence](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#recovery-endings-and-independent-committed-effects--october-22).
- [x] When every recovery point is unusable, preserve pending death and possessions and refuse automatic replacement. Controlled low headroom at all actual public return points passes native refusal with unchanged randomness; no prepared destination creates no session or reset. Current native review and actual loopback intake then qualify a separately prepared empty target, retained nondefault seed, new world/actor identities, single activation and receipt replay while preserving the lost source. No belongings, memory, relationships, accounting or authority are transferred. [Evidence](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#recovery-endings-and-independent-committed-effects--october-22).
- [x] Replay the woodland encounter and return after the territorial stag kills the player. A zero-duration strike phase previously published nonfinite animation progress, causing sight processing to stop the writer. Commit `af5c41c6a` reports that phase as complete. The optimized Rust server (SHA-256 `869e70e3d2cc…`) completed ordinary deer combat, then the territorial stag reduced Mike's health from 31 to 9 to 0. The dead body checkpoint recorded one berry retained and one straight pole left on the old body. **Continue near a campfire** returned Mike to the Southern resting hearth on life 3. He walked another half metre. The original Continue receipt, exact position, paused clock and retained berry matched after a cold restart.
- [ ] Identify the separate failure in the original November 26 database if it recurs in current play. That run disconnected on Continue with `Drive(Semantic(Reception(Execution(Invariant))))`, and two binaries refused that specific database on restart with `Records(CurrentFormat)`. The successful November 27 replay used a clean copy of the woodland route and fresh committed outcomes.

**Exit:** loss before camp and ordinary foreseeable resource loss have truthful viable continuation; unavailable recovery is understandable and offers a deliberate way to begin again without corrupting the original run.

## SV09 — Current-format integrity and complete-caller cost

**Dependencies:** SV02–SV08. **Owners:** canonical records, saved native work/definition validation, indexed selectors, current command/publication/read callers.

- [x] Verify native and PostgreSQL save/restore for spent inputs, retained tools, multi-output lineage, hearth holds, completed hearth, finite-repeat progress, actual knowledge/source and resource depletion. Reuse the actual camp/recovery checkpoints and [current craft/hearth continuation](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#survival-growth-and-restored-construction--october-22).
- [x] Reject independent malformed current records and changed definition dependencies before activation; no migration, old preparation alias, missing-default grant or creator-data reset is introduced. Five separately corrupted SQL recipe/definition records refuse before activation, and the preceding database marker refuses unchanged.
- [x] Share immutable recipe validation/arithmetic and one actor-scoped stock/tool preparation; use conservative local geometry. Prove no recurring global scan/history hydration is added.
- [x] Measure actual catalogue/menu/command/placement callers with 1,000 irrelevant lots, 100 known methods, 1,000 distant inert objects and sixteen selected repeats; include cold/warm/cancel/restore and counts of work examined. [Current service/SQL evidence](../verification/first-playable-world/2026/2026-10-24-repair-survival-and-restoration.md#survival-growth-and-restored-construction--october-22) includes actual partial craft/hearth restore, complete batches, Stop and stale-control refusal; renderer and retained-memory acceptance remain separate.
- [x] Run applicable focused existing/static checks and required CI. Keep actual UI and paid-provider evidence separate from fixtures; retain broader known qualification gaps accurately.

**Exit:** the current model is coherent and the added work has measured behavior through real consumers, with no unsupported scale claim or hidden policy relaxation.

## SV10 — Connected ordinary-player acceptance

**Dependencies:** SV01–SV09, required SH/cast/cooperation/roaming/speech/control integrations, FPV offered-build readiness.

- [ ] Name the build, exact opening, device/viewport, speed, provider settings, participants, time/spend authority and evidence type. Use the actual ordinary opening for the first meal. Cover the bare-handed route after loss of the starting kit.
- [ ] Observe an understandable first meal and kit, natural camp progress, useful expedition/reward, actual alternative invention and independent character consequence in the complete game's qualified traces.
- [ ] Include meaningful failure/return and a second activity where acquired gear/knowledge/camp/relationship changes options; do not force a preferred encounter or player choice.
- [ ] Observe effort/payoff, repetitive clicking, actual intervals between chosen meals during reading/building/conversation, readability, waiting, chosen stopping point and voluntary continuation. Record completed meal size and interruptions. Compare invented/known routes and a later genuinely useful application. Paper time/yield arithmetic and coached task completion do not establish fun.
- [ ] Reconcile actual findings, exact remaining gaps and accepted tuning changes in the existing world/spec/limits/FPV owners. Close only the acceptance demonstrated.

**Exit:** the selected survival subsystem supports the offered complete first-playable experience with the required evidence. A partial honest test remains useful but cannot close this row or FPV09.

## SV11 — Multi-day human food pacing

**Status:** Native delivery has focused signed evidence for late deprivation, partial injury restart, effective Energy limits, a fresh life and gathered work. Connected play and matched runtime cost remain open. [Evidence](../verification/embodied-survival.md#multi-day-human-nourishment) · [Behavior](../features/food-and-hunger.md) · [Bundled tuning](../worlds/base/survival.md#human-food-pacing-target) · [Implementation order and checks](../technical/food-and-hunger.md)

Signed scripted comparisons covered both walking to a meeting and eating at zero Food. The native meal path admits one or two exact owned portions and refuses stock removed before application. With initial Food and Energy matched, the review exposed both acute hunger and the separate effects of longer deprivation while keeping Eat and Walk available. [Meeting and meal evidence](../verification/personal-intentions.md#eating-or-keeping-a-meeting-while-hungry)

- [x] Offer an [immediately available portion](../technical/food-and-hunger.md#offer-an-immediately-available-portion) alongside a remembered walk. Signed checks consumed the exact portion once, kept a running Follow and refused a replaced lot. The isolated Jev pair chose eating in both hunger conditions. [Choice and effect evidence](../verification/personal-intentions.md#eating-or-keeping-a-meeting-while-hungry)
- [ ] Compare native preparation cost with many eligible residents. In a dense rating request, check how the extra portion affects remembered walks and optional evidence at the existing fit boundary.
- [x] Install the adult profile in preparation and creation. The native clock advances reserve, deprivation and passive harm. Preserve partial injury exposure on current-life reopen and reset the body on new life.
- [x] Connect effective Energy to rest and private feedback, and use the captured gathering and harvesting rate for both progress and the displayed estimate. Preserve ordinary meal admission and independent action choice.
- [ ] Extend the signed checks to a naturally foraging animal, an opening without Food, protected absence, rest at reduced capacity, and changes during harvesting or an exact Lab hold. [CARE01](recovery-and-care.md#care01--recover-after-surviving-an-encounter) owns its camp treatment caller.
- [ ] Compare the installed curve with the new curve in isolation at identical starting values, elapsed time, supplies and workload. Check acute hunger, three missed days, actual starvation, small meals, stability on daily rations, recovery through successive tiers on a sustained surplus, equal-time boundaries and a saved partial injury interval. When camp care is installed, check full Health recovery and first aid on either side of the starving threshold. Compare timing/cost of bodily updates and count notices and cognition opportunities during long quiet runs.
- [ ] In ordinary play compare an otherwise identical commitment while hungry, while impaired and while truly in danger. Record attempted and actual meals, work, travel or contact, interruptions, lateness and time available for other play. Distinguish a reason supported by the NPC’s evidence from an observer’s guess. In a short outing, check whether players find a reason to take food before any capacity loss. Recheck supply/readiness estimates for any opening adopting this profile. Retain normal choice, including a hungry character who keeps the engagement or a starving character who asks for food.

## Maintained records

- Design and scope: [feature specification](../projects/first-playable-survival-feature-spec.md), [technical design](../projects/first-playable-survival-tech-design.md).
- Exact authored content: [world profile](../worlds/base/first-playable-survival.md).
- Limits: [SVL01–SVL08](../limits/first-playable-survival.md).
- Integration: [FPV](first-playable-validation.md), [SH](editable-shelters.md), [INV](inventions-and-world-evolution.md), [needs design](needs-design.md).
