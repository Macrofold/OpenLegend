# Native animal responses

**Implemented, qualification in progress — 2026-10-22.** The bundled world uses
one installed native response profile for ground escape, bird flight and the
territorial stag's relinquishing withdrawal. The [combat tracker](../../maintainers/combat-and-threat-responses.md)
and [evidence](../../verification/combat-and-threat-responses.md) retain remaining
population, rendered-gameplay and acceptance gaps. Passing component checks does
not establish the complete world or independent player experience.

**Accepted extension; implementation and qualification remain open.** [Attention’s source audit](../../projects/attention-and-investigation-tech-design.md#11-existing-owners-and-required-extensions) reuses this single alarm/escape/settling/blocked controller for the selected acoustic and curiosity integration; its presence does not qualify those extensions.

## Playable purpose

A struck deer should run toward somewhere it can actually reach and remain uneasy while nearby people could still hurt it. Another person in its escape route matters even when that person did not deliver the blow. Obstacles should create readable changes of route. Leaving an animal alone should eventually let it settle and resume its ordinary life. The same episode must continue through pause and save/load without a new random route or an unexplained return to grazing.

The installed world rules choose these animals’ actions. The saved controller is called `native` in both the TypeScript and Rust implementations. These animals make **no Decision API, thought, reflection, narration-generation or memory-consolidation calls**. Authored options and scores supply variation within a small supported behavior family. This is permitted world policy under [engine/world boundaries](../../engine-and-world-boundaries.md#8-minds-agency-and-behavior); species instincts are not universal engine laws. People keep their separately designed cognition.

Realism serves readable play. A good route may initially be straight when the land is open; the requirement is purposeful refuge selection and obstacle-aware navigation, not a compulsory zigzag. A healthy hare or deer should usually outrun an ordinary person over the short escape distances in this world. Hunting therefore rewards approach, positioning and existing ranged tools. The design does not slow every animal until repeated punching becomes an effective pursuit technique.

## Scope and ownership

The installed world profile owns dangerous categories, allowed responses, separation distances, timing, route preferences and species locomotion values. The native behavior owner owns an animal's current response episode. Existing perception owns what that animal can detect; locomotion/navigation owns support, clearance, paths and actual movement; body/lifecycle owns injury, incapacity and death. These owners do not acquire competing copies of one another's state.

The generic kernel calls the selected trusted native controller through one installation point. It does not switch on `hare`, `deer`, `wolf`, `bear`, `human`, an entity name or an arbitrary prose instruction. Initial species-to-profile bindings remain authored in the base-world body/spawn definitions. Trusted code may implement the policy; arbitrary uploaded code and prose do not become executable behavior.

The first release supports ordinary grounded escape and the existing bird flight family. It also reuses escape for the territorial stag's injured withdrawal. The stag retains one existing territorial response owner for warning, pursuit and antler strikes; ordinary flight and territorial combat must never both move it during the same interval.

## What starts and renews an alarm

An ordinary animal enters an alarm episode when it sees [a person come near](#people-coming-near), or when it personally receives any of the following evidence:

- A harmful bodily contact, including an intercepted projectile. A blocked or harmless contact can still qualify as an observed attack attempt even when its injury is zero.
- A personally visible released shot or executed attack attempt against its own current body. Drawing a bow, aiming and winding up an attack do not start or renew alarm. Merely selecting, hovering over or considering an animal is not visible conduct and creates no alarm.
- A projectile's personally perceived passage within **1.5 metres of its body surface**, using the swept physical passage and that animal's actual perception. A shot elsewhere, an unseen archer's private target or the presence of a projectile in the world dictionary does not qualify.

Existing territorial entry rules may start the stag's territorial episode independently. Generic noises, offspring danger, another animal's cry, grazing proximity, odor and distant combat do not start ordinary alarm in this slice. Their later designs must provide actual supported sensory evidence instead of assuming them from a label.

Near-passage evidence uses only the projectile's actually traversed path before its first stopping contact. It cannot frighten a body beyond a wall the shot already struck. Each projectile/animal-life pair produces at most one passage alarm for that flight; a later impact is a distinct actual consequence, not a duplicate passage. No injury is invented for a near passage.

A fresh qualifying occurrence resets the continuous-clearance clock and marks the current route for review. It does not create a second physical lane, replenish health, renew paid cognition or allocate one durable episode per hit. Repeated observations of one physical source update its current danger record within the same episode. The committed occurrence remains precise in the event owner. A projectile received now does not refresh an unseen shooter's last-observed position or time; historical source attribution is not a new observation of the source.

## People coming near

**Wild animals run from people.** Seeing a person closer than the animal's distance starts the ordinary alarm, whatever the person is doing. Walking past, building a wall and stalking with a knife all count the same. The animal escapes, settles and goes back to its life by the rules below.

| Animal           | Runs when it sees a person within                                       | Why                                                                        |
| ---------------- | ----------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| Hare, deer, bird | **10 m**                                                                | It looks around once a real second, and a person walks 6.6 m in that time. |
| Wolf, bear       | **8 m**                                                                 | Bolder, but still not willing to share a clearing.                         |
| Territorial stag | Never. Its [own rules](#territorial-stag) say when it warns and fights. | It stands its ground.                                                      |

Distances run from body to body, not from center to center. A "person" is any body shaped like one: a player's character, an NPC or a walking construct. Someone dead, knocked out or absent from the world doesn't count.

**The animal must see them.** A person behind a wall or a boulder doesn't alarm it by being close, and neither does one beside a sleeping animal. A hunter with a knife or spear needs that: walking up to a deer in the open no longer works, because it runs faster than a person. A bow reaches [24 m](ranged-counterplay.md), so an archer can shoot before the animal runs. For now every animal sees all around itself. When [sight gets a direction](../../projects/vision-and-gaze-tech-design.md), coming up from behind will work too.

Four cases keep their own rules:

- **A wolf that is hunting** isn't put off by the people it hunts. [When wolves hunt people](first-playable-roaming.md#wolves-local-hunting-and-an-encircling-approach)
- **A bear that is eating or resting** defends that place instead. [Bears](first-playable-roaming.md#bears-and-the-existing-stag)
- **An animal that is already alarmed** treats the person as [one more danger](#potential-dangers-during-an-alarm).
- **Dogs, pets and other tame animals** aren't wary of people. The bundled world has none yet.

_Examples._ Mara walks across the clearing toward her building site. A deer grazing there looks up when she is about 10 m away and runs. By the time she starts on the first post, it is gone. Later she crouches behind a boulder, 4 m from a hare that never saw her arrive. The hare keeps grazing until she steps out.

## Potential dangers during an alarm

Once alarmed, the animal considers **every locally perceived potentially dangerous body**, not just its attacker. The initial authored danger classes are human bodies, construct bipeds, wolves, bears and a currently threatening animal with an admitted natural strike. A wolf doesn't count other wolves, nor a bear other bears, so an alarmed pack keeps together. A profile can select different danger classes in another world. An ordinary unarmed human still qualifies. Controller roles such as player and NPC are not a biological distinction: Ada and Mike both count.

Potential danger is a conservative animal response category, not proof that the other being intends harm. It does not change that being's legal status, relationships, combat target or private thoughts. A person walking past an already frightened deer can displace its refuge without being labeled an attacker.

Only the alarmed animal's permitted observations feed this set. A human behind a wall does not become known because the global spatial index finds them. The spatial index supplies conservative candidates to the existing perception checks; it does not grant knowledge. Visible dead or incapacitated bodies cease to be active bodily dangers under this initial profile. Losing sight of a living danger preserves a temporary last-observed estimate instead of either tracking it through walls or instantly forgetting it.

### Last-observed danger and unidentified attacks

Each observed body is bound to its exact physical life, with the observed position and observation time. An estimate survives for **480 game seconds** after the last qualifying observation. Its uncertainty radius grows from zero at **0.025 metres per game second**, capped at **6 metres**. The estimate is a local hazard region, not a prediction of the hidden body's actual movement. A new permitted observation replaces the estimate; a new physical life is a different source. Renaming is irrelevant.

While current exposure continues, use the body's currently permitted position with zero uncertainty; a stationary visible person cannot disappear from the danger set merely because eight seconds have passed since their first sighting. At loss of exposure, retain the last permitted point/time and start the remembered-region growth and expiry from that boundary. This maintains current native exposure without writing a new autobiographical event on every movement sample.

Receiving an unidentified blow does not disclose the attacker's ID or exact position. For a close bodily impact, retain the actual perceived contact location. For an unidentified projectile, retain the impact/passage location and incoming bearing if physically perceived. The initial escape preference points away from the incoming side, while the local contact area supplies the danger region. It never substitutes the shooter's hidden current coordinates. Unknown direction remains unknown; candidates then use the other known dangers and the stable tie rule.

An unidentified impact/passage region uses the same **480-game-second retention and uncertainty growth** as a remembered body estimate. Anchor its point, any perceived bearing and observation time to the actual personally received occurrence. A later distinct admitted observation of that same physical attack/projectile can update the region; looking at the location, repeated projection or unobserved source movement cannot refresh it. Expiry retires the estimate through the existing episode owner and can permit the in-place settling transition below. No live shooter reference or separate anonymous-danger timer is introduced.

An unobserved source disappearing, dying or leaving does not retroactively provide that fact to the animal. Its estimate expires normally unless permitted evidence resolves it. Expiry means that this finite native policy has stopped treating that old estimate as a current local danger. It is not proof that no attacker exists in the world.

There is **no nearest-attacker or top-N-danger cutoff**. All eligible dangers in the complete permitted local set affect direction choice and settling. A body estimate is keyed to the observed body life; a local passage/impact region is keyed to the exact committed attack or projectile source. Several observations of that same proximate source update one estimate. Only duplicate evidence about the same observed body/region coalesces: associating an arrow with a remembered shooter does not merge the arrow's local contact region into the shooter's remote body estimate. Distinct anonymous attacks retain their actual uncertainty. The existing complete-transition work budget handles excess work explicitly. Budget exhaustion cannot be turned into an empty danger set or a claim of safety.

## Separation and settling

The initial preferred avoidance radius is **12 metres from each dangerous body's physical surface**. For a remembered region, distance is measured to the nearest point of that region, with the observed body extent retained. A refuge is clear only when separation exceeds the avoidance radius by the **3-metre clearance margin**: at least **15 metres** from every current danger surface/region. Equality uses the existing spatial comparison tolerance; it does not oscillate because of floating-point residue.

These are animal comfort distances, not universal weapon ranges or invulnerability. A bow can remain dangerous beyond this distance. Fresh perceived executed attacks, near passages and impacts renew alarm. The policy must not inspect an unseen opponent's inventory or select an arbitrary weapon's maximum range as knowledge the animal has acquired.

An alarm has three physical situations, all owned by one episode:

| Situation | Native response                                                                                                             | Condition for leaving it                                                                                    |
| --------- | --------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Escaping  | Keep a valid route to a chosen refuge; prefer increasing separation from the complete danger set.                           | Reach a supported, clear stopping location and have no current qualifying executed attack/passage.          |
| Settling  | Stop ordinary roaming, remain visibly alert and continue local danger checks.                                               | Remain continuously clear for **240 game seconds**, with no fresh attack evidence; then end the episode.    |
| Blocked   | Stay in a physically legal position or take an admitted improving route; retain alarm and show the actual blocked response. | A meaningful change permits a usable route or establishes the current supported position as a clear refuge. |

Generic alarm, escape, settling and routine announcements are removed under [R1](../../projects/runtime-work-removal-recommendations.md#r1--remove-generic-animal-response-announcements-entirely). No received fleeing/alert label or inference replaces them. Observers receive actual movement, physical interactions and genuine sensory cues through their existing owners; an onset between samples can be missed. Private response state and danger identities do not become personal knowledge.
At the normal base-world **60 game seconds per real second**, 240 game seconds is four real seconds. Pause freezes the interval. Faster simulation changes its real duration normally. A wall-clock timeout, number of rendering frames or number of Decision API completions must not determine when an animal calms.

Crossing inside the 15-metre clear boundary resets `clearSince`, including during the final fraction of the four-second interval. Returning inside 12 metres additionally makes the route urgent to review. The gap provides hysteresis for route changes, while the continuous-clearance requirement remains strict. A danger moving between 12 and 15 metres can postpone settling without causing a new destination every frame.

The **12-game-second route-review cadence does not sample the clearance clock**. The temporal owner finds the first 15-metre entry along the animal's and each currently observed danger's actually executed piecewise trajectories, including a moving danger that enters and leaves between reviews. Growing remembered-region uncertainty has its own exact threshold and expiry boundaries. A newly permitted danger observation or loss of the ability to establish complete exposure is also a clearance dependency. These physical checks reveal no opponent's unexecuted route or hidden future intent. At `clearSince + 240`, process same-time contact, perception and capability consequences before testing completion against the complete current danger set. Incomplete preparation retains a pending boundary through the existing owner; it cannot certify an unchecked interval as clear.

While settling, a person approaching through the 15-metre boundary resumes escape. A fresh attack resumes it immediately even if the attacker is still farther away. Arriving at one refuge does not end alarm by itself. A route can continue through successive refuges until the clear interval succeeds; there is no fixed maximum distance from the original attack and no forced teleport home.

A stationary animal blocked **for lack of a usable route** can settle at its actual supported position when a danger/clearance boundary or due blocked review establishes complete current clearance and no current qualifying attack. Its voluntary settling capabilities must be available. Evaluate this before requesting another route: adopt the current position as the refuge and start a fresh `clearSince` at that boundary, with the ordinary full 240-game-second interval. This consumes no movement, pathfinding request or random draw and cannot be backdated to an unchecked earlier moment. A remembered danger expiring can enable this transition even when every movement endpoint remains unusable. Incomplete danger preparation, sleep, incapacity or falling cannot certify safety. A late prepared route must not overwrite the now-settling episode or consume a draw. This stationary transition does not interrupt an already admitted mover or flight.

For a grounded wandering animal, ending the episode schedules the next ordinary wander after the existing **120–239 game second** rest range, drawing that interval once from saved RNG. Keep the lightweight **0.4-metre** ordinary wander goal and select its heading once when due. Move to it through the same ordinary locomotion owner and profile speed, with real duration and collision checks; do not retain the old instantaneous displacement as a second movement path. No goal points back to the site of the attack merely because that is where the animal started. A perched bird resumes its admitted flight routine through the flight owner as described below.

## Refuge selection and movement

### Sequential ground escape

Choose the middle of the widest angular gap between all personally perceived or
retained threat bearings. Threats on opposite sides leave perpendicular choices;
randomly break tied gaps. An unidentified incoming projectile supplies its
perceived incoming bearing, never a hidden shooter position. With no directional
evidence choose a random bearing. Draw one leg length uniformly from **10–15 m**
and save it with the bearing and randomly selected left/right preference.

Try directions sequentially: **0°, ±5°, ±30°, ±60°, ±90°, 180°**, with the saved
side preference determining which side goes first. Admit at most one prepared
path request at a time. Resolve an endpoint on actual compatible support; ordinary
navigation may detour around a small wall. If the endpoint is unsupported or a
route fails/is too long, retain a physically valid shorter prefix on that bearing.
Exact support, body clearance, slope, floor and current geometry remain mandatory.
The animal need not see every point of its route, and routes are not scored for
optimal clearance from every threat. Physical navigation does not disclose hidden
actors or grant remembered terrain knowledge.

Accept the first usable route achieving **75%** of the desired displacement. If
none does, try at least **three angles** and accept the longest usable route
achieving **50%**. Without one, continue to **ten angles total**, then take the
longest physically usable result. A leg needs at least **0.5 m** progress. Limit
path length to **1.5×** the desired displacement and the existing **24 m** local
path bound. Progress is horizontal displacement, not distance spent on detours.
The best short route is rechecked against current bodies before admission.

### Navigation waits and continuation

Each request selects **world** or **entity** waiting. Absence selects the existing
world hold for ordinary callers. The animal profile selects entity-local waiting
for escape and ordinary native travel: the animal stands still while other bodies,
needs and the shared clock continue. Clock/needs updates do not replace its pending
attempt. Current origin, body, life, map, proposal and timeline fence late answers;
new danger or cancelled/obsolete work cannot resume from an old result. Waiting
can therefore delay an animal under real server load; this is an explicit gameplay
tradeoff, not simulated deliberation or a reason to drop elapsed world time.

Keep a usable admitted escape leg until arrival, physical obstruction or significant
new personally perceived danger. The **12-game-second** safety review updates
danger/settling without rebuilding the same route. Reaching an unsafe destination
starts a fresh leg. A physically trapped animal retries after **60 game seconds**
or a meaningful change. The clear-distance/continuous-settling rules above remain.
Saved randomness belongs to actual decisions, never navigation callbacks or views.

## Species speeds

Replace the current universal `animalFleeTilesPerSecond = 0.055` with the selected locomotion profile. Coordinates are metres and values are **metres per game second**, despite the older implementation's `Tiles` identifier. Normal-speed equivalents below use the existing 60:1 world clock exactly once.

| Initial profile              |            Ordinary travel, m/game second | Escape, m/game second | Escape at normal speed | Reason for this gameplay starting point                                                                                                         |
| ---------------------------- | ----------------------------------------: | --------------------: | ---------------------: | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Hare                         |                                     0.055 |                  0.24 |    14.4 m/s, 51.8 km/h | A small, fast fleeing animal should escape a person over a short open chase; within the broad capacity suggested by jackrabbit sprint examples. |
| Deer                         |                                      0.07 |                  0.20 |    12.0 m/s, 43.2 km/h | Clear speed advantage without using a reported maximum as constant routine travel.                                                              |
| Wolf                         |                                      0.08 |                  0.22 |    13.2 m/s, 47.5 km/h | Fast short withdrawal; ordinary travel is much slower than escape.                                                                              |
| Bear                         |                                      0.06 |                  0.20 |    12.0 m/s, 43.2 km/h | Large animals must not become slow pursuit targets simply because they look heavy.                                                              |
| Bird, grounded fallback      |                                      0.04 |                 0.075 |     4.5 m/s, 16.2 km/h | A grounded bird does not receive implausible mammal sprinting to compensate for missing flight coverage.                                        |
| Bird, admitted escape flight | Existing flight profile's ordinary cruise |                  0.25 |    15.0 m/s, 54.0 km/h | Initial fictional woodland-bird tuning; requires an actually admitted flight route and body clearance.                                          |

For comparison, the current ordinary person moves at **0.11 m/game second**, or **6.6 m/s** at normal speed, before scar adjustments. This project changes animal profiles, not the person's whole locomotion design. The installed animal profile enables the existing scar adjustment. Apply that factor exactly once to ground travel, escape and flight; ordinary route climb constraints remain in force. Escape speed is a policy mode, not an additional multiplier applied again by prediction or animation. Current evasion retains its own admitted speed. A body unable to move does not obtain motion from a positive profile speed.

These are selected **gameplay values awaiting playtest**, not measurements of the fictional species or a claim of calibrated biomechanics. National Park Service examples report white-tailed deer up to 30 mph, black-tailed jackrabbits up to 40 mph, Yellowstone wolves up to 35 mph, and Katmai bears faster than 30 mph. Those examples support a substantial short-chase advantage over an ordinary human; they do not establish one exact universal speed for all deer, hares, wolves or bears. No bird maximum is inferred from those mammal sources. See [research basis](#research-basis).

There is no new acceleration, stamina burst reservoir, turn-radius model, gait simulation or endurance pursuit in this release. Escape uses existing energy expenditure, and unsupported exhaustion mechanics are not invented for animals that currently have no food-driven need damage. Short routes and settling limit ordinary burst use in play; a deliberately continuous chase sustains the simplified speed only while existing bodily capabilities permit motion. The narrow selected rest rule below prevents routine night sleep during an alarm while preserving actual zero-energy rest, incapacity and the existing injury/wake owners. A separate burst/endurance model remains deferred.

### Ordinary rest and exhausted rest

This is a selected addition to the bundled [sleep policy](sleep.md), executed through the existing [status-effect owner](../../status-effects.md). It is part of this design, not current runtime support.

The selected native controller exposes a readonly **`nativeResponseActive`** status-condition field. It is true while its exact current body life owns an escaping, settling or blocked episode, including a temporarily movement-disabled episode. It is false in routine behavior or for a resolved entity/world without an installed native response family; absence never selects the bundled animal policy. An unresolved target remains an inapplicable condition under the existing status rules. This fact is derived from the one response owner, not saved as another attribute, feeling or status instance.

Change the bundled `wilderness:restorative-rest` definition's **automatic activation** condition to the following semantic expression, using the existing finite `all`/`any`, numeric, clock and field operators plus that one new readonly field:

`controller != player AND (energy <= 0 OR (local time in 22:00–06:00 AND energy < 70 AND nativeResponseActive == false))`.

Keep its existing applicability, energy-below-maximum activation condition, energy regeneration, full-energy completion, interruption rules and **300-game-second** reactivation delay. Thus ordinary night rest cannot start in the middle of alarm. Automatic rest at zero energy still has its existing authority; the response neither creates energy nor supplies locomotion while a status forbids it.

Add **`perceived-danger`** to that world's restorative-rest `interruptOn` list. For each newly admitted qualifying alarm observation, the selected native policy may emit that end reason once when its body is alive, not incapacitated, has the applicable energy attribute and its energy is **greater than zero**. In this world's nonnegative energy range the existing condition vocabulary expresses the last check as `energy != 0`; missing energy fails the condition. Dispatch through the existing status interruption/deactivation owner. Do not write the active status, action slot or capability flags directly. The normal status end event, work release and cooldown occur once.

This is an **edge interruption tied to the actual observation**, not an automatic-deactivation rule of `alarm AND energy > 0`. The latter would wake an exhausted sleeper on the first tiny regeneration increment. An old retained alarm or energy gain alone cannot replay a wake request. A genuinely new permitted danger can wake a sleeper who has recovered some energy. Existing injury interruption remains independently authoritative. Current sleep suppresses perception, so an unseen/unheard nearby human cannot manufacture the required observation; an actual bodily hit still follows its current interruption rules.

Intake the event's already-permitted alarm evidence before reconciling same-boundary automatic night rest. Apply any selected status ending through its owner, then recapture effective motion/perception capabilities before starting escape. Zero-energy rest and any other capability loss clear the settling clock. Exact episode/observation identity deduplicates the wake attempt across replay and save/load. This rule adds no new animal need bar and does not change ordinary people's rest selection.

### Territorial stag

Do not apply the new deer escape speed to antler preparation, pursuit timing or all territorial movement through an accidental shared multiplier. Its current 0.75 factor over ordinary person travel corresponds to **0.0825 m/game second**, or **4.95 m/s** at normal speed. Preserve that deliberately readable encounter pursuit value in an explicit territorial locomotion profile for this slice; retain its existing antler timings and territory decisions. When its existing health threshold selects withdrawal, hand movement to the shared escape response with deer escape speed and the complete danger set. Its former fixed refuge is captured as one known preferred candidate, outside the twelve generated local points. It still needs exposed terrain, compatible support and an actual route through the same complete batch. Unsafe arrival excludes it. Preference only breaks the existing interchangeable clear-choice band after corridor safety and retained-route continuity; it cannot buy a worse route. After settling, the cache remains relinquished under the existing encounter policy.

## Bird flight and unsupported routes

The same controller receives an alarm whether a bird is perched or already flying. It records the personally acquired cue immediately. The flight owner keeps control of the body and redirects it only through a valid, swept connection in the admitted flight graph.

The separate diagnostic camp starts the woodland bird at rest on the lookout deck. It leaves in response to a perceived alarm. The authored graph still has west `(12, 34.5)` and east `(28, 20)` ground refuges, with height and support resolved by the initializer. Seeded rocks and decorative trees stay outside their authored 1.5-metre clearing radius. Once the bird can safely return, the route ends on the deck. Existing saves retain their authored routes and physical state. The earlier [stand-alone flight checks](../../verification/spatial-cadence-main-integration.md#stand-alone-rust-airborne-alarms) cover the east escape and return corridors under the previous opening. Complete integration qualification remains with CTR03–CTR04.

**Perch experiment.** In the packaged Mac game, fresh Main's bird stayed at the lookout through 10,273 game seconds. A separate contact replay on rebuilt Rust took the living bird to its west refuge and back to the deck, where it settled again. The ordinary contact event now records the permitted alarm even when the animal has a flight route. The existing controller owns the escape. Compare quiet openings over the same first 900 game seconds on the standard performance worker to measure flight work and server time. Check a reachable airborne contact separately.

For the starting woodland bird, author at least two alternative escape destinations/perches and connections into the existing air corridors, on distinct sides of the clearing. Rank valid destinations against the same complete danger set using **three-dimensional body separation** and corridor clearance. A high perch is useful only when its physical position actually meets those tests. Its mere `perch` label does not make it safe.

Ground rings/frontier points do not invent air destinations. New aerial choices come from the admitted corridor/perch graph and obey the same local exposure rule. An authored connection supplies a locomotion option while knowledge of the terminal perch still depends on exposure. A retained in-progress flight keeps its actual route until a permitted replacement exists. The bird stays at a clear escape perch while settling. After the episode ends, the flight owner may follow an authored connecting edge from that perch toward the deck. If no edge is usable, the bird stays perched.

The flight executor may replace the remaining route at the next ordinary waypoint or at a currently provable clear connection to another admitted corridor. The accepted replacement retains the current physical position and spends only subsequent time. A perched bird with a valid takeoff edge can leave immediately after the alarm. New flight routes use the normal installation, validation and save owners.

Without safe aerial coverage, an airborne bird follows a valid remaining corridor toward the best admitted alternative and remains alarmed; it does not land in an unsafe place merely because one named loop says so. If all remaining movement is invalid, use the existing explicit flight/falling recovery. A grounded bird lacking a usable takeoff edge uses its supported ground escape or blocked behavior. Missing coverage is shown in developer inspection as unsupported navigation, never as a successful escape or proof that no safe airspace exists.

## Continuity, inspection and authoring

Persist the exact policy pin, animal physical life, alarm start/cause references, mode, current danger estimates with original observation times, chosen refuge, current movement ownership reference, next review, `clearSince`, blocked-input signature and any consumed random selection. Paths continue in the existing movement/flight owner; do not add a second authoritative path to animal state. The saved sequential attempt and best shorter path survive waits; threat-query indexes and navigation meshes are derived and rebuilt as needed.

Validate the current format before installation: finite positions/times, compatible support, correct profile/life references, valid mode-specific fields and a bidirectional match to any active movement owner. A settling animal has a valid `clearSince` no later than the current simulation time; an escaping animal cannot claim settling completion. Historical evidence may outlive its physical source. Old source identities do not authorize new observations. Death ends living response, incapacity/falling suspends movement with its pending alarm retained under the body owner, and explicit compatible restoration resumes without replaying the initiating hit or drawing again. Current development saves follow [the current-format policy](../../save-and-load.md#current-format-validation); this feature adds no legacy reader or migration.

Incapacity, uncontrolled falling or any status that removes voluntary locomotion, including sleep, clears `clearSince` and puts the episode in `blocked` with reason `capability-unavailable`; time unable to perform the settling response does not complete it. The actual status/fall/body owner retains its physical continuation, and the animal adds no voluntary mover. The animal's sensing capability independently determines whether new observations can update its estimates. On regaining supported voluntary motion, review the remaining permitted evidence and choose escape or begin a fresh clear interval. Death clears active control state while source history remains; a later new body life starts without reviving the dead life's alarm.

Ordinary players see permitted physical behavior: fleeing, alert after fleeing, visibly blocked, the current visible path movement and actual injury. They do not see the animal's hidden destination, all retained threats, a telepathic fear percentage or a global red combat label. A creator/developer with the existing appropriate inspection grant may inspect the selected policy, mode, actual route outcome, timer, source evidence and refusal reason. These details make debugging possible without giving animals narrated thoughts.

Natural-language world authoring can select this supported native family, choose among its admitted options and edit its exposed profile values. It must report that a den, offspring defense, training or a new locomotion method is unsupported when the corresponding mechanism is absent. A supported edit selects the new profile for **future episodes**. The active episode, its pending refuge proposals and all subsequent route legs retain that episode's exact compatible profile pin until it ends or is explicitly cancelled through its owner. Merely selecting a newer future profile neither invalidates those proposals nor changes their speed, scoring or deadlines. A change to the episode's bound pin, controller or physical life does invalidate its pending proposal. Keep required pinned definitions available until dependent work retires; removal otherwise refuses before mutation. There is no silent fallback to the bundled species constants.

## Deliberately deferred animal possibilities

These remain useful repertoire material, with **no implementation or cognition dependency for the present escape slice**:

- Defensive strikes when cornered; threat displays, bluff charges and brief pursuit to drive a threat away; explicit natural weapons and contact/recovery rules must exist first.
- Offspring protection, escorting juveniles, defending a mate, den, nest, food or carcass; family/claim identity and actual nearby dependents determine applicability.
- Herd cohesion, flocking, pack cooperation, alarm calls, following a fleeing neighbor and dilution of individual risk; these need local observations and bounded coordination, not hive-wide perfect knowledge.
- Predation with hunger, prey selection, stalk/approach, pursuit effort, abandonment, feeding and competition. Wolves and bears being danger categories now does not implement this ecology.
- Distinct freezing, hiding, crouching, escape into a burrow, climbing, swimming, diving or seeking a perch; each requires compatible bodily capability, real accessible refuge and truthful concealment.
- Habitat/den familiarity, revisiting useful places, scent and tracks, day/night and seasonal behavior, learned wariness, habituation, taming/training and individual temperament.
- Injury-sensitive gait, acceleration, cornering, burst effort, fatigue and recovery; introduce them only when they improve a chosen hunting or escape experience instead of adding upkeep.
- Rare optional model cognition for a deliberately selected important animal, unusual organism or transformed person. Such a profile could interpret sparse event summaries, current body/needs, sensory affordances, learned history and native options, retaining native locomotion between decisions. It would need explicit call budgets, urgency/debounce, unavailable-provider behavior, continuity and independent evidence tests. It is **not** a requirement for ordinary animals, an automatic consequence of being named, or an excuse to replace this cheap native controller.

The broader design can support qualitatively different lives. A cautious animal may seek cover, a territorial one may hold ground, a well-fed predator may decline a chase and a frightened animal may defend itself when escape is impossible. The present release deliberately stops at coherent escape plus the existing stag combat behavior.

## Research basis

The following primary sources were read on 2026-10-17. They provide narrow examples and design inspiration, not calibration of this fictional world:

- [National Park Service: white-tailed deer asset description](https://npgallery.nps.gov/AssetDetail/FAAF1C49-155D-451F-67035E5A16196F6E): running capacity and visible alarm signals.
- [National Park Service: black-tailed jackrabbit](https://www.nps.gov/whsa/learn/nature/black-tailed-jackrabbit.htm): fast bounding escape, with reported sprinting up to 40 mph. This does not make zigzagging mandatory for every animal or every route.
- [National Park Service: Yellowstone wolf facts](https://www.nps.gov/yell/learn/ys-24-1-yellowstone-wolf-facts.htm): ordinary travel and short maximum speed differ. Only that narrow locomotion distinction informs this design; dated population figures are not used.
- [National Park Service: bear safety in Katmai](https://www.nps.gov/katm/planyourvisit/bear-safety-in-katmai.htm): bears can move faster than people and respond differently with their perceived situation. This is design context, not player-facing wildlife advice.

## First-playable feeding and predation integration

The [roaming profile](first-playable-roaming.md) and [technical design](../../projects/first-playable-roaming-tech-design.md) now complete the selected finite animal feeding, local pack hunting and bear-territory design. [RW](../../maintainers/first-playable-roaming.md) owns its implementation. CTR remains the owner of alarm, all-danger refuge navigation and escape speeds. RW must use the same single movement owner, and a fresh attack takes precedence over uncommitted hunting. Actual sleep retains the installed perception/action restrictions; routine awake idling is not restorative sleep. This closes that selected first-playable design slice, without claiming runtime predation, complete ecology, reproduction or broader pack communication.

## Maintained records

- Implementation: [combat and threat response tasks](../../maintainers/combat-and-threat-responses.md); the existing animal adapter dependency remains linked from [base-world work](../../maintainers/base-world.md).
- Limits and constraints: [base-world body and escape inventory](../../limits/base-world.md#bw12--remains-and-native-escape), with [navigation bounds](../../limits/spatial.md#sp01) and [recurring-work requirements](../../performance/preparation.md#design-recurring-work-before-implementation).
- Related design: [feature specification](../../projects/combat-and-threat-responses-feature-spec.md) and [technical design](../../projects/combat-and-threat-responses-tech-design.md). The implementation tracker owns staged acceptance and evidence; the project documents own integration with person cognition and combat input.
