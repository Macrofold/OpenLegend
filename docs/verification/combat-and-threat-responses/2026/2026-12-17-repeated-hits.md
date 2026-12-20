# Repeated hits and late warnings

[CTR08](../../../maintainers/combat-and-threat-responses.md#ctr08--reconsideration-and-prompt-service) · December 17 local Mac game, two punches then a knife strike. Evidence comes from the saved fight, surviving PostgreSQL transaction records and existing model results. The exact revision of the game executable was unavailable. The code review used `be505f6f0`. These are observations of one fight.

## Decisions and available targets

- **First punch.** Mara's decision used the supplied actions. Having an action history made inspection available even in danger. It scored 0.73, the only choice above the 0.70 threshold. This requested a page of her own past attempts and learned methods for a later decision. She could evade but the only supplied strike target was a hare.
- **Second punch.** The recorded attacker was correct. The player's body was absent from the permitted references for Mara, Ada and the mercenary. Mara's only other person was Ada. Ada and the mercenary each had the other. Those were the actual addressed recipients. An undirected shout was also possible. There is no evidence of the speech executor swapping targets.
- **Knife.** Mara received the hit. Scores were 0.44 for a supplied choice, 0.43/0.11/0.01 for the three generation routes and 0.01 for continuing. No route reached 0.50. The server stopped before rating actions or generating speech. The addressed-speech exception did not apply.
- **Movement.** Tavin's shout was accepted. His requested move specified interrupt, while the offered move required replace. He had no active or suspended plan, and his saved task generation stayed at zero. Rejecting the mismatch preserved the offered action. The receipt incorrectly implied his task had changed. The decision contract requires the [exact work mode](../../../technical/situation-aware-cognition-context.md#103-transition-mode-appears-once).

The [attention policy](../../../../packages/domain/src/worlds/base/attention.ts) grants temporary priority for 120 game seconds. [Current choices](../../../../native/simulation/src/capture/npc_selection.rs) use detailed attention or an authorized expansion. At game time 18,736 all four still attended to the player. By 18,756 the priority had expired. Mara and Tavin had dropped the player while Ada and the mercenary retained them. That save completed 7.86 s after the knife command, before Tavin's job at +9.44 s. His only available human target was Mara. The mercenary later addressed the player correctly. The earlier punch receipts show the missing targets, but the precise attention transitions for those punches were unavailable.

## Where the second warning waited

The mercenary’s warning took 29.345 s from the second punch command to game completion, before voice synthesis.

- **8.993 s** — He was finishing a response to Ada until +1.867 s. The hit and his previous reply were saved together. The server timestamped Mara's job at +5.085 s, Ada's at +6.875 s, the mercenary's at +8.993 s and Tavin's at +11.131 s. The [scheduler](../../../../native/game-server/src/npc/schedule.rs) waits for saved evidence, refreshes changed actors through separate serialized world reads and inspects one actor per pass. Other actors' model calls overlapped. No per-pass trace survives to divide the remaining 7.126 s between saves, reads, contention and wakeups.
- **3.132 s** — Preparation and three calls. Attention took 0.344 s, routing 0.486 s and action rating 0.509 s. About 1.247 s elapsed between the attention and routing calls. The timestamps do not identify the work inside that gap. The supplied-action route won at 0.57, then the mercenary's best action scored 0.65, below 0.70, escalating to generation.
- **16.916 s** — One generation request. Macrofold reported 0 queue wait and 16.506 s with the Azure OpenAI provider. GPT-5 mini received 30,827 input tokens. Of 495 output tokens, 256 were [reasoning](https://developers.openai.com/api/docs/guides/reasoning) and the remaining 239 covered the structured decision, including attention, the utterance, private thought, readiness and their identifiers. There is no per-field token count or provider-internal timing.
- **0.304 s** — Generation receipt to game completion.

Median provider time across the 13 nearby generations was 4.928 s. The slowest request alone reported zero cached tokens. The other 12 reused 1,152 each. A similar 499-token response took 4.928 s. No provider-internal wait, first-token or decode breakdown was available. Cache misses alone cannot explain the outlier from this evidence.

## Signed checks

The revised Mac development server used disposable copies of the game and a loopback provider. Reusing the knife scores on an autonomous turn yielded `route/uncertain`. An explicit decision to continue yielded `route/native`. Ada's warning succeeded while an interrupt request against a replace-only follow action returned `work-transition`. With the offered replace mode, Tavin spoke, started walking toward Mara's last observed position and moved. These checks exercise admission and execution with supplied responses. They do not establish voluntary protection, latency improvement or live model quality.

Two runs recorded Tavin's movement and then failed the five-second worker shutdown deadline (`ShutdownIncomplete`). Both included a subsequent NPC job, one cancelled and one completed. The installed binary closed cleanly after movement with no second job. The revised server also closed cleanly with one job when paused after walking started, before movement finished. These cases do not isolate the cause. A separate attempt without player control produced no movement decision and the loopback provider did not support an unrelated memory request.

## Mechanical experiments

**Signed Main replay.** The control debug executable (`750161c98217` SHA-256 prefix, exact source unknown) and the instrumented game at `71db54017` used separate fresh local worlds. Both admitted two punches and the knife (5, 5 and 8 damage). All four NPCs acquired each hit. A second character reached the controlled provider before the first character’s held request was released in both builds. This rules out a universal single-job limit. It does not isolate the delay in the recorded fight. The first control run stopped observing too early. The revised driver waited for the first hit-aware request before checking overlap.

With the original routing, seven decisions ended at `route/uncertain`. With the new routing the controlled 0.44 winner advanced to ratings. An action rated 0.65 remained below the execution threshold. Idle choices showed Replace once. Mara's immediate decision omitted the history lookup and a later ordinary turn offered it again. Other observers could recall a hit without receiving it as a decision cause. Seeing a reference in recall does not establish that the decision could select the attacker.

The unoptimized profiling build initially exhausted a Tokio worker stack on the punch. An 8 MiB worker stack completed the scenario. Simultaneous trace producers also dropped 11 of 7,884 marks. With the diagnostic stack setting and concurrent recorder access, the default launch wrote 7,885 marks with no drops or truncation, stopped cleanly and reopened in Rust. These are functional checks. They do not measure speed, narrator quality, free choices or playback.

### Who can respond

At `71db54017`, the four NPCs recorded the attacker on all three hits. None of the 12 references had a continuous sight identifier. The opening had already established sight, so native confirmation correctly skipped unchanged samples. Separately, ordinary observed contact without a prior warning could reach recall but fail to initiate a decision.

With the opening and witness fixes through `ac4f8a7df`, **12 of 12** references carried the sight proof. All four NPCs had a hit-driven turn with an attacker and victim, attacks against the player and the player in the permitted speech recipients. Seven such rating requests included 37 attack options, 93 explicit Replace labels, no repeated modes and no new history lookup. Quiet turns kept the lookup. The server wrote 9,071 trace entries without loss, shut down and reopened. This combined check establishes availability. It does not measure either change in isolation.

On `ec423311c`, all 58 physical sight detections in the checked opening carried a span. Signed checks with controlled answers exercised the following cases.

- **Recipient.** Ada and the mercenary each successfully warned the player in separate runs. With Mara's reply held, the player walked behind a screen until sight was lost. Her completed reply returned `stale-body`. Only Ada's earlier warning to the player was saved. No redirect or voice purchase occurred. The server reopened the save and recorded 9,062 trace entries without loss.
- **Concurrent speech and contact.** In both submission orders, Mara received the injury and the addressed line in one decision and could rate physical options. The hit led both decisions. Speech as the selected lead remains unverified.
- **Arrow.** One shot caused 18 damage. Ada acquired the release and impact of the same arrow and could target the shooter. Mara felt the impact and Tavin saw it. Neither had seen the release, neither received the shooter's identity and neither got a new history lookup. The save reopened successfully. Losing and reacquiring the shooter in flight remains unverified.

### Direct Responses

The signed game used synthetic history, controlled judgment scores and no escalation. Its original JSON-object POST put the required JSON instruction only in the top-level field. Actual Luna and Terra requests returned HTTP 400 on `input` without usage. The corrected game sends the trusted instruction and schema in a developer message alongside a separate user message. Both models returned completed JSON. Each call used low reasoning, a 1,024-token limit and `store:false`.

| Direct request                                                   |  Input | 30-minute cache writes | Output | Of which reasoning | Estimated USD |
| ---------------------------------------------------------------- | -----: | ---------------------: | -----: | -----------------: | ------------: |
| Luna, exact corrected game POST                                  | 28,963 |                 28,960 |    101 |                  0 |      0.003671 |
| Terra, earlier fixture with corrected messages and changed model | 26,287 |                 26,284 |     92 |                 22 |      0.033318 |

The local driver forwarded one held game request to OpenAI and returned its original response to the same job. The mercenary's warning reached `apply/responded` and the game settled 3,671 microdollars. A separate synthetic invalid completion ended at `generate/invalid-output` and settled its known usage. Terra was checked at the provider boundary only. No judgment service was billed. The two rejected requests had no usage evidence. The [standard rates](../../../ai-providers.md#direct-openai-defaults) give an estimated $0.036989 for the two completed requests. Different prompts and models prevent a latency or behavior comparison with the historical Azure call.

Offline operator checks covered direct and mixed keys, partial prices, deployment precedence, shared grants, long inputs, aliases, invalid completions and a single injected dispatch. An explicit $0.25 catalog request was unavailable with a $0.12 ceiling and available at $0.25. A $0.30 ceiling reserved no protected margin for a $0.573 exchange. These are configuration examples, with no provider charge.

### Current game startup

The initial creation profile encoded unavailable AI purposes as a map, which the scalar profile contract refused even with AI off. With one setting per unavailable purpose, both a disposable activation and configured Main passed review, activation, clean shutdown and a separate Rust reopen. The fresh development world retained its 166 authored entities, Watchpost placements, terrain, artwork and configured Play access. Verification used zero AI budget and recorded no provider attempts.

### Signed review checks

December 18, Mac debug server with controlled local providers and fresh PostgreSQL games. These are functional comparisons against the retained server (SHA-256 prefix `8dfde2ca4c67`). The candidate at `d63ff63ca` reopened each completed game. No speed or live behavior claim follows from these comparisons.

- **Repeated hits.** In a world offering only level 2 generation with a simulated $1.50 ceiling, the old server included level 4 in the required allowance and disabled directed replies. The candidate enabled them. All four NPCs received both punches and the knife. All 14 requests with combat roles omitted new history inspection. The opening validator accepted 58 stamped physical detections and rejected a copy missing one stamp.
- **Attribution.** The shooter’s impact changed from an observed event to a self event. Ada saw the release and acquired the attacker. Mara felt the impact and Tavin saw it without identifying the attacker. In the separate held-warning scene, Ada addressed the player. The game refused Mara’s warning after she lost sight of the target (`stale-body`). It neither redirected the warning nor purchased audio.
- **Zero-fee deployment.** With mutual sight and only the synthetic deployment credential, the control accepted Send but failed before dispatch. The candidate settled one route and one generation for the signed job at zero reserved and spent, with the exact pinned revisions and one saved reply.
- **Unidentified speaker.** When the player spoke from six metres behind Mara, her account recorded a direct call with no source ID. At `d63ff63ca` the chat completed without a reply request. Its receipt also excluded that utterance from ordinary scheduling. At `a5a5e78ed` the same call reached routing and generation with “Unknown speaker”, no speaker body reference and no player ID. An explicit Retry after a malformed answer reused the original speech event and saved one reply. A whisper from 17 metres produced no hearing record for Mara and no directed reply request.
- **Protected allowance.** With a simulated $0.51 ceiling, a zero-fee judgment and direct Luna generation, the signed call settled and saved one reply. Narration and summaries were unavailable. This used a loopback Responses endpoint and did not exercise a long-history cache miss.

The final debug build reopened the configured Main save at revision 2, paused. [CTR08](../../../maintainers/combat-and-threat-responses.md#ctr08--reconsideration-and-prompt-service) and [CR02](../../../maintainers/cognition-redesign.md#cr02--semantic-levels-and-immediate-speech) track the remaining isolated comparisons and provider checks.

**December 19 mechanical checks.** Signed local games used separate fresh Main saves and controlled providers. The retained build (`c6e50c144586` SHA-256 prefix) and review build (`38e74e6e1558`) ran the same two punches and knife strike for 5, 5 and 8 damage. These runs check behavior. Their work counts differ and cannot establish a speed change.

- With a simulated $0.60 ceiling, all 12 automatic route requests in the control offered unaffordable generation. All 11 in the candidate offered only native and level 1. The direct conversation retained levels 2–4 in both. On contested stale reads the next selection repeated the same NPC 6/6 times in the control and served a peer 4/4 times in the candidate.
- With $2 simulated and the mercenary’s call held, Ada’s hit decision reached the provider before release. With one slot, other NPCs only started after release. Both runs completed seven direct generations with empty operations. Each receipt retained 80 input tokens (20 cached, 10 written) and 24 output tokens (5 reasoning), settling at 42 simulated microdollars. An earlier fixture omitted required `queries` and correctly failed validation. A misspelled cache-write rate prevented startup. Offline injections with null or array breakdowns returned usable text without a price.
- The final history build (`5028540014f7`) reopened both signed archery saves. When Mara was hit, the control omitted the shooter’s own attacker reference. The final build granted it to the shooter and Ada, who saw the release, and withheld it from Mara and Tavin. When the bow mark was hit, the control recorded injury at zero damage and gave Ada an attacker link. The final build preserved her shooter identification without injury or combat roles. An unequipped bow returned equipment guidance. Offline Main also distinguished the inert mark from a hit on Mara. The configured Main save reopened paused at revision 2.

## Scheduling measurements

The [isolated worker comparisons](../../../benchmarks/combat-and-threat-responses/2026/2026-12-17-reaction-latency.md) follow the pilot below. They distinguish jobs that used the hit from other jobs by the same NPC.

**Managed pilot.** On a standard [server worker](../../../performance/measurement.md), campaign `3e38b209-59e2-4d22-ae13-f8fea98e2344` compared `74f2803be` with exploratory continuation build `06cb68dac`. Each ran one cold and one steady signed episode with a controlled provider. All four saved three hits for 5, 5 and 8 damage and five accounts per hit, including the player. The held route was ambient in each episode. All traces reached the 32,768-entry cutoff. Discarded counts were 834 and 10,242 on control and 253 and 9,826 on candidate. Seven steady job timestamps lacked full admission joins. The earlier toolchain package did not match the dependency lock, so the first campaign produced no game results.

The captured intervals locate some costs but cannot qualify a speed change. Among joined jobs, median cursor read to timestamp ranged from 3.45 to 6.20 ms across the four episodes. Median timestamp to registration ranged from 1.57 to 2.65 ms, with one 131.76 ms outlier. No observed registration to start handoff exceeded 0.021 ms. In the cold control, Mara's slot was occupied for 3.221 s of a 3.250 s save notification to job timestamp interval. A different mercenary interval lasted 1.798 s from slot release to next job timestamp, with 1.558 s parked and no proof of eligibility. Neither window identifies the historical hit. These observations overlap other work and must not be added together.

### Before provider admission

All four pilot episodes preceded the [dispatch save experiment](../../../projects/ordered-async-saves.md#durable-notification-epr05-seam). Of 185 matched prepare-to-admit intervals, **83 exceeded 500 ms**. All 83 contained a covering save acknowledgement and 82 had a recorded flush enqueue. Among the long waits, per-episode medians were 938–960 ms through admission, including 885–928 ms before enqueue. After acknowledgement the longest wait was 0.715 ms. Only ten long waits contained a recorded covering demand. The writer combines demands, so the trace does not identify the caller.

Job admission already requested a save. A later provider request could capture newer evidence and wait passively for its save. This accounts for a repeatable delay inside decisions. Time spent finishing a prior job can block a later job for the same actor, but this observation cannot identify the historical 7.126 s **after** the earlier job ended. The measures exclude any separate pre-escalation wait.

## Follow-through

The [ordinary game design](../../../projects/combat-and-threat-responses-tech-design.md#ordinary-game-reaction-latency) covers admission tracing, grouped reads, continuous versus lost participant links, urgent history inspection, exact modes, highest-score routing and a separate conduct-before-dialogue experiment. The [provider design](../../../ai-providers.md#direct-openai-defaults) covers the direct OpenAI comparison. The [CTR08 tasks](../../../maintainers/combat-and-threat-responses.md#ctr08--reconsideration-and-prompt-service) separate mechanical correctness from voluntary behavior.
