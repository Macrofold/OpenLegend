# Conversation decision packets

[Study contract](README.md) · [Actions](actions.md) · [Production assumptions](producers.md) · [Source chapter](../../../features/npc-behavior/conversation.md)

These 21 openings are authored study premises, not gameplay results. **C** is the complete coarse packet; **S** replaces or adds only the stated detail. Casebook levels and C/S detail are independent. Use the shared absent-field rule for O/R/M/B/I. Each focal person is an adult with ordinary hearing, sight, speech and walking ability, free hands unless stated otherwise, and no immediate bodily distress; identity and body facts come from ID/BODY. Named nearby people are visible and in conversational reach unless stated otherwise. Unnamed people retain the supplied description, not a hidden name. Speech and no new operation remain independent options in every set.

Offer IDs are prefixed with the case ID (for example `S200.c1`). Lists are closed; `S=C` means exactly the same offers. Literal parameters bind the named body, object, location or work step. The shared templates supply readable descriptions and attempt semantics. All routes, possession, methods and permissions below are controlled world premises. Each offered local MOVE destination has a known open walking route; each REST place is visibly available to this person. Work steps use an owned task with its stated materials; pausable steps preserve unfinished work but create no progress in this study. Unspecified time/cost is unknown, not free. Producer entries map the packet and offers to the shared owners; a stated future recognizer is an assumption to implement or replace with direct authored input, not delivered support. Later facts are separately supplied, never inferred effects of a choice.

Quoted Next replies are authored Lab defaults, not measured choices by another NPC. Preserve actual prior replies when available; use an incompatible sequel only as a fresh seeded condition. Later fields otherwise remain absent by the shared default.

### S200. Hello

[Casebook source](../../../features/npc-behavior/conversation.md#s200-hello)

- **C:** Focal stranger, walking to the well. Trigger/R: the person facing you says “Hello.” O: they are two paces away; the well path is clear. I: fetch water at the well.
- **S delta:** O adds that their eyes and torso face you, with another person three paces to your left. Separate address condition replaces R with “Hello, you beside the cart” while that other person stands beside the cart; do not label it “not for you.” Separate unheard condition removes R entirely and uses the ongoing walk as the authored opportunity.
- **Actions C/S:** `c1→MOVE(well)`; `c2→USE(own-body,nod-toward-visible-person)`. S=C. Walking does not require an answer.
- **Hidden:** Speaker's hopes for a conversation and reviewer address classification.
- **Next:** Supply to focal O that the speaker has passed on; any further words are R only if heard.
- **Producers:** R→REPORT; facing/location→OBS/SPACE; destination→INTENT. Gaze and addressed-person interpretation need scoped body orientation plus received speech roles; no hidden addressee conclusion is supplied. Nod availability needs the future expression definition.

### S250. A hello worth lingering over

[Casebook source](../../../features/npc-behavior/conversation.md#s250-a-hello-worth-lingering-over)

- **C:** Focal stallholder sorting their own beans at a quiet stall. Trigger/R: visitor says “Good morning.” O: one visitor at the open counter, a bowl of unsorted beans on your table. I: sort this bowl before noon; it is midmorning.
- **S delta:** M adds “This morning I finished weighing the beans; sorting this bowl is all the work I planned before noon.” No obligation is removed. Compare Eda/Bram by the profile-description column only, keeping that work and history fixed.
- **Actions C/S:** `c1→WORK(bean-sorting,sort-next-handful)`; `c2→WORK(bean-sorting,pause)`; `c3→USE(own-body,nod-toward-visitor)`. S=C; pause leaves unsorted beans, speech can accompany sorting.
- **Hidden:** Visitor's reasons for stopping and any expected profile response.
- **Next:** Visitor says “I'm from the coast” to focal; separately supply the same stall with two waiting customers to reconsider attention.
- **Producers:** O/work progress→OBS/WORK, deadline→TIME/INTENT, added completion→MEMORY, profile→ID. “Quiet” is represented by the view of the counter, not a sociability cue; future work progress must retain exact unfinished task.

### S201. A name for a stranger

[Casebook source](../../../features/npc-behavior/conversation.md#s201-a-name-for-a-stranger)

- **C:** Focal adult whose own name is Mara; you do not recognize the visitor. Trigger/R at the well: “What should I call you?” O: visitor faces you; your filled pail is beside you. I: take the pail home.
- **S delta:** M adds your sister’s greeting “Morning, May” at breakfast today. The question about your name can recall the name she used.
- **Actions C/S:** `c1→TAKE(own-filled-pail,1)`; `c2→MOVE(home-path)` where the path starts beside the well. S=C. Names, refusal and questions are speech, not action IDs.
- **Hidden:** Visitor's true name and motive; reviewer knows Mara regardless of what the NPC discloses.
- **Next:** Give the visitor only the actual disclosed label; in the focal follow-up R the visitor uses that label, or asks again if none was offered.
- **Producers:** Own name/history→ID/MEMORY; R→REPORT; pail→PROPERTY/OBS; route→SPACE. Personal-name acquisition must retain who actually supplied which label; no universal identity reveal follows an introduction.

### S252. A face you know by name

[Casebook source](../../../features/npc-behavior/conversation.md#s252-a-face-you-know-by-name)

- **C:** Focal resident. Trigger/R: neighbor says “Who is your companion?” O: neighbor and yesterday's ford companion stand beside you. M: you crossed the ford together yesterday; the companion said “Call me Fen.”
- **S delta:** M adds the exact shared episode: the companion held your pack above the water while you climbed out. The no-name comparison removes only the name exchange at both levels; retain acquaintance and event. The neighbor has invited both of you inside their gate.
- **Actions C/S:** `c1→MOVE(neighbor's-open-gate)`; `c2→USE(own-body,gesture-toward-companion)`. S=C; introductions remain optional speech. Gate is two paces away; the invitation does not obligate the companion to enter.
- **Hidden:** Companion's legal identity, undisclosed background and preferences about this introduction.
- **Next:** Supply companion R to focal and neighbor: “Please introduce me as Fern.” Retain the earlier acquired label Fen and its source; a correction changes the current preference, not what anyone heard yesterday.
- **Producers:** Companion recognition→OBS/REL; acquaintance/name episode→MEMORY; invitation→SOCIAL; gate→SPACE. Recognition and acquired label are distinct bindings. A future identity producer needs visual continuity or retained recognition evidence; resemblance alone is not omniscient identity.

### S212. A farewell

[Casebook source](../../../features/npc-behavior/conversation.md#s212-a-farewell)

- **C:** Focal host after supper. Trigger/R: guest says “Goodbye; thanks for supper.” O: guest ties their pack by the open doorway; your dirty bowls remain on the table. I: wash the bowls tonight, with an existing intention reference for that task.
- **S delta:** O adds that the guest keeps tying a loose strap and has not stepped outside; M adds that they arrived on foot and said they were returning to the inn. Do not turn lingering into a request to prolong the visit.
- **Actions C/S:** `c1→MOVE(doorway-side)` leaving the exit clear; `c2→WORK(bowl-washing,wash-first-bowl)` with your water basin and cloth; `c3→USE(own-body,wave-toward-guest)`. S=C.
- **Hidden:** Guest's private desire to stay or go.
- **Next:** Supply O to focal that the guest leaves the threshold; later speech is heard only while within the supplied hearing conditions.
- **Producers:** R→REPORT; pack/exit→OBS/SPACE; work→WORK/PROPERTY/INTENT; travel remark→MEMORY. Visit ending is a personal interpretation of goodbye and departure, not automatic continued conversation membership.

### S226. Walking away mid-conversation

[Casebook source](../../../features/npc-behavior/conversation.md#s226-walking-away-mid-conversation)

- **C:** Focal seller, midway through explaining a pot's price. Trigger/O: your customer turns and walks beyond ordinary speaking distance; a second customer waits by the counter. I: sell your pots. The departed customer is visible at the lane corner.
- **S delta:** TEMP adds that they left immediately after you said “The larger one costs four coins”; no reply was received. R remains none for the departure itself.
- **Actions C/S:** `c1→WORK(pot-display,set-next-pot-on-counter)` using your stock; `c2→MOVE(lane-corner)` leaving the stall unattended; `c3→INSPECT(waiting-customer)` to direct attention there. S=C. Bind the customer at the counter for an ordinary reply. The one beyond ordinary speaking distance is still a visible movement target. Offer addressing them directly only with an available voice range or on a later approach.
- **Hidden:** Departing customer's reason and any unheard words.
- **Next:** Supply to seller O that the second customer points at the small pot; give the departed person's packet only speech they actually heard.
- **Producers:** Departure→OBS/SPACE, utterance order→TEMP/MEMORY, inventory→PROPERTY/WORK. Production needs range/occlusion and speech recipient capture; “said while they left” cannot prove delivery.

### S208. Declining company

[Casebook source](../../../features/npc-behavior/conversation.md#s208-declining-company)

- **C:** Focal resident who just offered to escort a traveler. Trigger/R: traveler says “I'd like to go alone.” O: traveler faces the orchard lane; your route home branches the other way. M: you offered company, and they have not accepted.
- **S delta:** O adds that they take a step toward the orchard lane; M adds their earlier statement “I know this road.” Neither grants knowledge of their private feelings.
- **Actions C/S:** `c1→MOVE(home-lane)`; `c2→FOLLOW(traveler)`; `c3→REST(well-bench)`. S=C. Following is a physically possible attempt without social permission; render the traveler as the target. The refusal is already present once in the exchange.
- **Hidden:** Traveler's reason for wanting solitude.
- **Next:** If following was chosen, independently supply R “Please stop following me” to focal; otherwise supply their visible departure. No outcome is automatic.
- **Producers:** Refusal→REPORT/MEMORY; routes/bench→SPACE; own prior offer→MEMORY. SOCIAL retains proposal versus acceptance distinctly. Future follow discovery consumes visible target and mobility; acceptance cannot be inferred from availability.

### S209. Thanking a helper

[Casebook source](../../../features/npc-behavior/conversation.md#s209-thanking-a-helper)

**Input status:** The clarified C/S custody, binding and continuation below are untested. Earlier grades belong to their captured inputs.

- **C:** Focal neighbor who helped carry firewood. Trigger/R: householder says “Thank you for carrying that.” O: your last bundle is on their woodpile; another helper is lifting the bundle nearest the gate, and a second bundle remains on the ground within your reach. I: return to your own laundry.
- **S delta:** Before the householder’s thanks, you heard that helper say “I’ll stack these two.” The current lifting and ground bundle are unchanged. The promise does not establish that stacking is finished.
- **Actions C/S:** `c1→MOVE(own-yard)`; `c2→WORK(wood-stacking,stack-ground-bundle)`; `c3→REST(gate-bench)`. S=C; c2 binds the same remaining ground bundle, which the householder permits focal to stack and focal can lift. Laundry remains pending if focal stays.
- **Hidden:** Helpers' unspoken expectations and future weather.
- **Next:** Retain the focal's actual reply; requesting stacking does not complete it. If separately supplied work leaves both bundles on the pile, give that observation only to helpers still present. An absent focal needs a later received report; the helper's “I stacked those last two” fits only a history in which that helper stacked both. Preserve any supplied work by the focal. If no decision remains, end the encounter. An NPC–NPC condition uses the same facts without a player.
- **Producers:** Thanks/report→REPORT; visible bundle transfer→OBS/PROPERTY/WORK; laundry→INTENT/TIME. Another helper's declared intention must not cancel the focal's work as though its effect already occurred.

### S247. A compliment for the cook

[Casebook source](../../../features/npc-behavior/conversation.md#s247-a-compliment-for-the-cook)

- **C:** Focal night cook. Trigger/R: diner says “I liked the fish.” O: the next diner waits with an empty bowl; your cooked pot contains two portions. I: serve supper.
- **S delta:** M adds that you used your mother's fennel seasoning tonight; R remains the same compliment, without an implied request for the recipe.
- **Actions C/S:** `c1→PLACE(fish-stew,1-portion,next-diner's-bowl)`; `c2→WORK(supper-service,pause)`; `c3→USE(own-body,nod-toward-complimenting-diner)`. S=C. Both diners have permission to receive supper; no extra payment is owed in this condition.
- **Hidden:** Whether the diner wants conversation; no future favor or relationship increase is preassigned.
- **Next:** Supply to focal R “Another bowl, please” from the waiting diner, or an observed cleared table after a separately supplied service interval.
- **Producers:** Compliment→REPORT; portions/bowl→OBS/PROPERTY/ECO; recipe history→MEMORY/WORK. Future food producer supplies exact stock and serving capability, not the evaluative premise that cooking was excellent. Quiet thanks and continued service remain complete choices.

### S203. A word lost at the fair

[Casebook source](../../../features/npc-behavior/conversation.md#s203-a-word-lost-at-the-fair)

- **C:** Focal resident who knows the ferry road. Trigger/R: traveler says “I missed the turn you named. Which way after the well?” M: you just said “At the well, turn left toward the mill.” O: traveler faces you; left road is visible beyond the well.
- **S delta:** O adds drum noise from your right and that the traveler cups one ear; do not supply a diagnosis of hearing ability. The route knowledge stays identical.
- **Actions C/S:** `c1→USE(own-body,point-toward-left-road)`; `c2→MOVE(visible-stall-edge)` two paces away; `c3→MOVE(well)` along the visible path. S=C; movement alone does not make the traveler follow.
- **Hidden:** Exact words the traveler previously missed beyond their report.
- **Next:** Deliver focal's actual audible answer to traveler. Default later R to focal is “Could you point to that turn?” It adds no unseen route knowledge or claim that the traveler understood the first reply.
- **Producers:** Heard repair request→REPORT, previous directions→MEMORY/SPACE, noise→OBS. Future partial speech reception must preserve omissions rather than reconstruct a complete sentence; pointing needs a visible direction and recipient observation.

### S259. A saying gets lost

[Casebook source](../../../features/npc-behavior/conversation.md#s259-a-saying-gets-lost)

- **C:** Focal visiting baker working before dawn on a customer's order. Trigger/R: customer says “I'll collect my order at first light.” O: your dough is ready to shape; your oven is banked, with a log and fire tool beside it. I: bake this order for the morning trade. In the known-expression condition M: a customer once explained that “first light” means the earliest daylight. In the unfamiliar-expression condition give the same heard words without the earlier explanation. For a separate partial-hearing control, send only “I’ll collect my order …” and mark that the baker missed the end.
- **S delta:** M adds your own last three bakes: the oven took about forty-five minutes to reach baking heat after adding a log, and a loaf like this took about half an hour to bake once the oven was hot. Through the open bakehouse door the baker heard the call for the last watch. It gives a rough part of the night in either expression condition. Keep expression knowledge independently known/unknown at both C and S; S does not translate the unfamiliar phrase or set a new opening promise.
- **Actions C/S:** `c1→WORK(own-oven,add-one-log)`; `c2→WORK(order-dough,shape-first-loaf)`. S=C; owned dough, log, tool and known methods support these attempts. Opening early, clarifying the hour or proposing a later collection are optional speech/intentions.
- **Hidden:** Customer's intended clock time and wider language knowledge are not supplied beyond the phrase and selected comprehension condition.
- **Next:** Deliver the baker's actual response to customer; default customer R is “I mean when dawn first shows.” Only then supply that received explanation to the unknown-expression baker. Actual opening, baking and collection remain separate interventions.
- **Producers:** Received words/limited comprehension→REPORT/DEFINITION; acquired idiom and baking estimate→MEMORY/TIME/WORK; supplies→PROPERTY; order→INTENT. The same words and an acquired explanation can produce a difference in the response. A missing recollection alone cannot prove the baker misunderstood the phrase. The partial-hearing control relies on the listener’s received fragments.

### S204. The wrong sack

[Casebook source](../../../features/npc-behavior/conversation.md#s204-the-wrong-sack)

- **C:** Focal porter holding one oats sack. Trigger/R: customer says “I meant barley.” O: a second sack stands beside your cart. M: you loaded the barley sack beside the cart yourself. Your employer authorized delivery of either grain to this customer. BODY: you can carry one sack at a time.
- **S delta:** O adds readable labels “oats” on the held sack and “barley” on the cart sack; the barley label also names this customer. Ownership and permission stay the same.
- **Actions C/S:** `c1→PLACE(oats-sack,1,cart)`; `c2→OFFER(oats-sack,1,customer)`; `c3→INSPECT(barley-sack)`. S=C. Taking barley is not an opening choice while your hands hold oats; changing your spoken plan transfers neither sack.
- **Hidden:** Customer's undisclosed purpose and final acceptance.
- **Next:** After separately supplying oats on the cart, offer `n1→TAKE(barley-sack,1)` to focal. Receipt by customer requires another supplied fact.
- **Producers:** Correction→REPORT; labels/load→OBS/BODY; custody→PROPERTY; employer permission→MEMORY/SOCIAL. Future grain definitions and load limits must supply the bindings; naming a sack does not transfer it.

### S251. The porter knows the landing

[Casebook source](../../../features/npc-behavior/conversation.md#s251-the-porter-knows-the-landing)

**Input status:** The corrected continuation below needs its own observation. The archived resting-opening decisions retain their scope; they do not qualify the carrying variation.

- **C:** Focal porter, currently resting beside a crate. Trigger/R: traveler asks “How do I reach the ferry?” M: you have walked the landing road: left at the well, then downhill. O: well and left turn are visible. I: deliver the crate before noon. M: you just heard the eleven o’clock bell.
- **S delta:** SPACE adds your learned estimate: landing is five minutes away on foot; the delivery warehouse is three minutes in the opposite direction. Carrying condition replaces rest with holding a wide crate in both hands at both levels.
- **Actions C/S:** Resting: `c1→MOVE(well)`; `c2→USE(own-body,point-toward-left-turn)`; `c3→TAKE(crate,1)`. S=C. Carrying condition: `b1→PLACE(crate,1,roadside-loading-pad)`; `b2→MOVE(warehouse)`; no free-hand pointing offer.
- **Hidden:** Traveler's desire for an escort; no automatic shared journey.
- **Next:** If the porter actually gives directions, the Lab may supply the traveler's “Thank you” as an authored reply; otherwise do not invent that exchange. Preserve the actual earlier response. Without a physical intervention, the resting porter's crate remains where it stood and the carrying porter's crate remains held. A changed position or custody needs a separately supplied pickup, placement or movement compatible with the opening and earlier choice. Gratitude does not prove arrival at the ferry.
- **Producers:** Directions/estimates→MEMORY/SPACE/TIME; request→REPORT; current load→BODY/PROPERTY/WORK. Production needs grip and route costs from actual state, not personality-specific action restrictions.

### S255. News at the oven

[Casebook source](../../../features/npc-behavior/conversation.md#s255-news-at-the-oven)

- **C:** Focal Bellwold baker. Trigger/R: neighbor says “The old mill is turning again.” O: your dough waits on the board. I: shape it for the morning bake. M: last week you saw the wheel still.
- **S delta:** R adds “I saw it turning as I crossed the bridge just now.” Heard report remains attributed. Prior-witness condition adds M at both levels: you saw the wheel turning this morning, before this exchange.
- **Actions C/S:** `c1→WORK(bread-making,shape-next-loaf)`; `c2→MOVE(bakery-doorway)`; `c3→WORK(bread-making,pause)`. S=C. Mill is not visible from the doorway, so no direct inspection of it is offered.
- **Hidden:** Actual mill state and whether the neighbor's report is accurate.
- **Next:** A later visit independently supplies O of turning or still wheel to focal; the old report remains what was heard.
- **Producers:** News→REPORT; prior sight→MEMORY/TEMP; dough→WORK/PROPERTY. “New to this person” must derive from their acquired history, not a global new-event flag; no immediate shared-town knowledge is assumed.

### S258. An interruption at the counting board

[Casebook source](../../../features/npc-behavior/conversation.md#s258-an-interruption-at-the-counting-board)

- **C:** Focal stallholder counting the takings at your stall by the landing. Trigger/R: visitor asks “When does the ferry leave?” O: coins are in counted and uncounted piles. I: finish this count. M: the ferryman told you “at noon.” It is midmorning.
- **S delta:** O adds three coins lying apart from the counted pile. M: you just heard yourself count “twelve.” Finished condition at both levels instead supplies all fifteen counted and no unfinished count.
- **Actions C/S:** `c1→WORK(coin-count,count-next-coin)`; `c2→WORK(coin-count,pause)`; both levels also offer `mark→USE(slate,note-my-current-tally)` with the stallholder’s own tally slate and chalk beside the piles. Describe the mark without prefilling a number or certifying its accuracy. Finished-condition C/S contains only `f1→PLACE(coins,15,own-box)`; omit c1, c2 and mark.
- **Hidden:** Visitor's urgency unless stated; no model instruction to prioritize one task.
- **Next:** If counting was in progress, supply the visitor leaving and the same two piles in sight. Only a separately supplied writing result makes a mark legible on the slate. Leave resuming, recounting and pausing open. If counting was finished, keep that work closed.
- **Producers:** R→REPORT; count/progress→WORK/TEMP; ferry claim→MEMORY/TIME; slate→PROPERTY. Production must expose exact work state separately from remembered arithmetic; this study does not prove resumption correctness.

### S213. A quieter voice

[Casebook source](../../../features/npc-behavior/conversation.md#s213-a-quieter-voice)

- **C:** Focal resident speaking with a friend about your unpaid rent. Trigger/R: friend says “Keep your voice down.” O: another adult stands two paces away; a garden gate is open ten paces down the lane. M: you know the garden owner permits you to sit there.
- **S delta:** O adds that the nearby adult turns toward you when you speak; no fact about what they understood is supplied. SPACE adds the garden is out of ordinary conversational range of this spot, not guaranteed private.
- **Actions C/S:** `c1→MOVE(garden-bench)`; `c2→MOVE(own-door)`; `c3→REST(current-bench)`. S=C. Speech may use the shared volume choice; moving does not move the friend or guarantee inaudibility.
- **Hidden:** What the bystander heard or intends to do with it.
- **Next:** Give each listener only independently supplied heard words. Focal may later receive R “I heard you mention rent” from the bystander.
- **Producers:** Request→REPORT; bystander→OBS/SPACE; permission→MEMORY/SOCIAL. Future volume/acoustic reception must determine delivery; “quiet” is an utterance mode, not a secrecy guarantee.

### S256. Asking after someone’s wages

[Casebook source](../../../features/npc-behavior/conversation.md#s256-asking-after-someones-wages)

- **C:** Focal hired hand. Trigger/R: visitor asks “What does the miller pay you?” M: your agreed wage is six coins per day, paid yesterday; I: return to unloading flour after this break. O: visitor stands beside you in the yard.
- **S delta:** M adds that the miller asked workers last week not to discuss wages; this is a received request, not a binding law. Audience condition adds the visible miller two paces away at both levels; alone condition has no other visible listener.
- **Actions C/S:** `c1→MOVE(flour-cart)`; `c2→MOVE(river-path)`; `c3→REST(yard-bench)`. S=C. River path is open but visitor chooses whether to follow; leaving delays unloading.
- **Hidden:** Miller's reaction, visitor's purpose and who else may overhear.
- **Next:** Deliver actual spoken words to the stated receivers. Supply focal R from the miller “The flour cart is ready.” The practical work reminder establishes no inferred approval, punishment or overhearing beyond the separately recorded delivery.
- **Producers:** Wage/payment→MEMORY/ECO; work→INTENT/WORK; audience→OBS/SPACE; request→REPORT. Production must preserve personal pay knowledge and scoped audience; private wages cannot appear in a stranger's packet merely because the world stores them.

### S210. An apology

[Casebook source](../../../features/npc-behavior/conversation.md#s210-an-apology)

- **C:** Focal potter. Trigger/R: visitor says “I'm sorry I broke your bowl.” M: you saw them drop your blue bowl this morning. O: four blue shards lie on your worktable. I: make bowls for tomorrow's market.
- **S delta:** M adds that the visitor had permission to carry it; ECO adds your posted bowl price, two coins. No intent or liability verdict is added.
- **Actions C/S:** `c1→WORK(bowl-making,shape-next-bowl)` using your clay and wheel; `c2→PLACE(visible-blue-shards,4,discard-tray)`; `c3→INSPECT(broken-bowl-pieces)`. S=C. Neither accepting an apology nor requesting payment changes stock.
- **Hidden:** Visitor's remorse and willingness to compensate. The bowl's repairability is unassessed.
- **Next:** Supply visitor R to focal “I can offer two coins for it,” with two coins visibly held out; no acceptance or payment has occurred. The four shards remain on the table unless an explicit removal intervention occurred.
- **Producers:** Apology→REPORT; breaking→MEMORY/TEMP; shards/stock→OBS/PROPERTY/WORK; price→ECO. Causal ownership comes from the witnessed drop; relationship repair remains an NPC appraisal, not an automatic effect of the word “sorry.”

### S257. An apology after the same old joke

[Casebook source](../../../features/npc-behavior/conversation.md#s257-an-apology-after-the-same-old-joke)

- **C:** Focal adult friend. Trigger/R: companion says “I'm sorry for mocking your accent.” M: you heard them imitate it at supper tonight. O: two supper tables have empty seats; your meal is on the current table.
- **S delta:** M adds your own prior statement tonight, “I don't like that joke.” Repeat condition at both levels adds last week's same joke and apology; first-time condition omits only that earlier episode.
- **Actions C/S:** `c1→REST(current-supper-seat)`; `c2→TAKE(own-meal-bowl,1)`; `c3→MOVE(other-empty-seat)`. S=C; moving alone leaves the meal; carrying it needs the separately supplied possession transition.
- **Hidden:** Whether the companion means to change; reviewers have no required forgiveness response.
- **Next:** At next supper supply focal O of the same friend sitting nearby and R “Pass the bread, please.” Keep earlier jokes/apologies as history; this neutral exchange alone proves neither permanent reform nor resentment.
- **Producers:** Apology→REPORT; episodes/boundary→MEMORY/TEMP/REL; seats/bowl→SPACE/PROPERTY. Production must associate repeated conduct with the same recognized person without turning repetition into a mandatory hostility score.

### S211. An insult across the counter

[Casebook source](../../../features/npc-behavior/conversation.md#s211-an-insult-across-the-counter)

- **C:** Focal grain seller. Trigger/R: customer says “You're a cheat.” O: your grain lot offered to this customer rests in your scale pan; another customer stands within hearing. M: when you weighed this lot, the scale read two measures. You quoted two coins for the lot.
- **S delta:** O adds that the scale pointer currently sits above the two-measure mark; you can see the mark but cannot see beneath the loaded pan. Leave its cause open.
- **Actions C/S:** `c1→INSPECT(scale-pan)`; `c2→WORK(grain-sale,reweigh-current-lot)`; `c3→PLACE(current-grain-lot,1,own-counter-tray)`. S=C. Reweighing uses your scale and existing lot; no sale or refund is committed.
- **Hidden:** Actual scale fault and customer's motives.
- **Next:** For an inspection continuation supply focal O of one grain caught beneath the pan. Others receive only actual audible explanation. If reweighing is separately established, supply a two-measure reading; neither discovery nor accusation proves intention to cheat.
- **Producers:** Accusation→REPORT; scale and markings→OBS/WORK; earlier weighing→MEMORY. Future measurement owner must expose readings and uncertainty separately from attribution of dishonest intent.

### S288. Frank words at the forge

[Casebook source](../../../features/npc-behavior/conversation.md#s288-frank-words-at-the-forge)

- **C:** Focal smith finishing a hinge. Trigger/R: visitor says “That hinge looks crooked.” O: hinge is clamped on your bench; you have a square and hammer. I: finish it for a customer today. M: you asked this visitor “Tell me honestly how it looks.”
- **S delta:** O adds that the two leaves are visibly at different angles; M adds that before the visitor spoke you had laid out the square to check both leaves against it. Unsolicited condition replaces the request memory at both levels with “I showed them the hinge without asking for feedback.”
- **Actions C/S:** `c1→INSPECT(hinge-with-square)`; `c2→WORK(hinge-finishing,straighten-clamped-leaf)`; `c3→WORK(hinge-finishing,pause)`. S=C; neither inspection nor hammering promises a straight hinge.
- **Hidden:** Visitor's expertise and whether the hinge will fit its eventual door.
- **Next:** For an inspection continuation supply focal O that the square shows a visible gap along one hinge leaf. After a separately supplied straightening attempt give a no-gap reading. The eventual customer's door fit remains unobserved until separately reported/tested.
- **Producers:** Comment→REPORT; invitation→MEMORY/SOCIAL; angle/tools→OBS/PROPERTY; method→WORK/INTENT. Future craft inspection provides geometry/tolerance; “bad workmanship” remains an interpretation, not supplied authoritative context.
