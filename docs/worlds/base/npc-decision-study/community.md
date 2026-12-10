# Community decision packets

[Study contract](README.md) · [Actions](actions.md) · [Production assumptions](producers.md) · [Source chapter](../../../features/npc-behavior/community.md)

These 17 authored openings use the shared C/S, absent-field, optional speech/no-operation and later-intervention contracts. Focal people are adults except Tess Neris, twelve; they have ordinary sight, hearing, speech, mobility and no immediate bodily distress, with free hands unless stated. ID/BODY owns those premises. Known people have only the stated acquaintance/history; public role does not disclose private thought or imply authority beyond the supplied terms.

Action lists are closed, with case-prefixed IDs and literal bindings. Unknown duration/cost stays unknown. Each offered local MOVE destination has a known open walking route and each REST place is available to the focal person. Shared templates describe own attempts or explicit travel intentions, never a whole community's agreement. Every physical result and passage of time is separately supplied in a compatible later intervention or a fresh seeded condition. Producer entries distinguish current scoped evidence from semantic recognition or institutions that a future provider would need; these packets do not establish implementation. Hidden and Next remain reviewer-only at the opening.

Quoted Next replies are authored Lab defaults, not measured choices by another NPC. Preserve actual prior replies when available; use an incompatible sequel only as a fresh seeded condition. Later fields otherwise remain absent by the shared default.

### S207. An invitation to sit

[Casebook source](../../../features/npc-behavior/community.md#s207-an-invitation-to-sit)

- **C:** Focal adult traveler at an inn. Trigger/R: adult at the next table says “Would you like to sit with us?” O: one empty chair beside them, your own chair and meal at your current table. I: eat before setting out again.
- **S delta:** R adds their “No one else is expected”; O adds that the empty chair is within a clear three-pace path. The report is not proof against a later arrival.
- **Actions C/S:** `c1→MOVE(invited-empty-chair)`; `c2→REST(current-chair)`; `c3→TAKE(own-meal-bowl,1)`. S=C; moving alone leaves your bowl behind. Sitting with someone does not oblige conversation or a continued journey together.
- **Hidden:** Host's motive, other diners' private attitudes and future table occupancy.
- **Next:** Supply observed arrival at the chair after an explicit movement intervention, then R “Where are you headed?” from host to traveler. If focal declines, use that question at the original table only if heard; no relationship penalty is presumed.
- **Producers:** Invitation→REPORT/SOCIAL; seats/path→OBS/SPACE; meal→PROPERTY; onward plan→INTENT. Future invitation binding needs inviter, recipient and offered place; an empty chair alone does not reveal that it is reserved or welcome.

### S254. A toast at the harvest table

[Casebook source](../../../features/npc-behavior/community.md#s254-a-toast-at-the-harvest-table)

- **C:** Focal adult guest seated at a harvest meal. Trigger/R: neighbor says “Will you give the first toast?” O: your filled cup is on the table; neighboring diners look toward you. M: you know this feast celebrates the harvest. I: no duty to speak supplied.
- **S delta:** M adds that at last year's feast a guest raised a cup without speaking and the table drank. This is observed custom, not a required script or guarantee of today's response.
- **Actions C/S:** `c1→USE(own-cup,raise-toward-table)`; `c2→CONSUME(own-drink,1-sip)`; `c3→REST(current-seat)`. S=C. Speech can compose a toast, ask someone else or decline; cup raising does not make others drink.
- **Hidden:** Audience expectations and whether they like the guest.
- **Next:** Give diners the actual audible words and declared visible cup movement, then supply focal O of two diners raising cups. That result is an intervention, not a prediction; a wordless toast remains possible.
- **Producers:** Request→REPORT; attention/cup→OBS/PROPERTY; prior feast→MEMORY/SOCIAL. Future ritual recognition links acquired precedent to context; universal ceremonial rules or compulsory speech are not introduced.

### S239. Taking someone's turn

[Casebook source](../../../features/npc-behavior/community.md#s239-taking-someones-turn)

- **C:** Focal customer in the mill yard. Trigger/O: a newcomer steps between you and the miller and begins speaking. M: you arrived before them and have been waiting for service. O: miller is at the counter; open yard offers room to leave. I: collect one sack of your flour.
- **S delta:** TEMP adds your witnessed sequence: you arrived, miller asked you to wait while closing a ledger, newcomer entered afterward. No moral verdict or formal queue rule is supplied.
- **Actions C/S:** `c1→MOVE(counter-side)` leaving room for others; `c2→MOVE(yard-exit)`; `c3→REST(waiting-bench)`. S=C; none obtains service or displaces the newcomer automatically.
- **Hidden:** Newcomer's knowledge of who arrived first; miller's private scheduling priorities.
- **Next:** Give miller actual statements and their own witnessed facts; supply focal R from miller “Who came first?” Later service remains a separately supplied effect, not the phrase “my turn.”
- **Producers:** Current position→OBS/SPACE; arrival order→MEMORY/TEMP; collection→INTENT/PROPERTY. Future queue/order recognition must rely on observed temporal sequence and local service custom, not a global entitlement flag.

### S292. Whose quarrel is this?

[Casebook source](../../../features/npc-behavior/community.md#s292-whose-quarrel-is-this)

- **C:** Focal bystander outside the bakery. Trigger/R: one disputant calls “Tell her I was here first!” O: two adults argue beside the bread counter; baker is visible inside. M: you arrived after their shouting began. I: buy bread when served.
- **S delta:** R adds the other disputant's exact “I was waiting while he went to the pump.” No adjudication is supplied. Witness condition replaces M at both levels with the actual seen sequence: first disputant arrived, stepped to pump, second arrived and stood at counter.
- **Actions C/S:** `c1→MOVE(baker's-doorway)`; `c2→MOVE(own-waiting-place)`; `c3→INSPECT(current-counter-area)`. S=C. Inspection can show present positions, not recover unobserved arrival order.
- **Hidden:** Local queue expectations unless learned; either disputant's private intentions.
- **Next:** Deliver focal's actual words to the selected audience; supply focal R from baker “I can serve you both after this loaf.” A later supplied order of service is not proof the focal persuaded anyone.
- **Producers:** Claims→REPORT; observed order→TEMP/MEMORY; positions→OBS/SPACE; purpose→INTENT. Future witness retrieval retains missing coverage and conflicting reports; a request to take sides does not grant certainty.

### S23. An afternoon back on the green

[Casebook source](../../../features/npc-behavior/community.md#s23-an-afternoon-back-on-the-green)

- **C:** Focal parent and fiddler, holding your baby at home. Trigger/R: known neighbor says “I'll watch the baby here if you'd like to play this afternoon.” M: they cared for this baby on two previous afternoons; you watched them feed the baby and later saw the baby lying quietly. I: you miss playing with the band. O: cot and one portion of the soft food you fed the baby yesterday are ready; fiddle is yours. M: you know the short lane to the green from rehearsals.
- **S delta:** R adds neighbor's “I'll send for you if I need help”; SPACE gives your known two-minute path there. M: band said today's set lasts an hour. No guaranteed safe care or enjoyment is asserted.
- **Actions C/S:** `c1→PLACE(baby,1,own-cot)` using the supported safe placement premise; `c2→TEND(baby,rock-in-own-arms)`; `c3→REST(home-chair)`; `c4→TRAVEL(green,known-short-lane)` as own intention, not departure while carrying/entrusting baby. S=C.
- **Hidden:** Neighbor's future success and baby's future needs.
- **Next:** Supply accepted care arrangements and own departure separately. Caregiver receives O baby crying and reaching toward the food, R parent permitted this portion; parent later receives neighbor's “The little tune settled them.” Reports do not prove feeding or comfort.
- **Producers:** Offer/history→REPORT/MEMORY/REL; needs/supplies→CARE/PROPERTY; schedule→TIME; participation→INTENT. Future caregiver authority, feeding capability and care results remain distinct; this study does not implement childcare simulation.

### S22. Tess takes her boat to the sea

[Casebook source](../../../features/npc-behavior/community.md#s22-tess-takes-her-boat-to-the-sea)

- **C:** Focal Tess Neris, twelve. Trigger/R: father says “I'm taking pottery to the coastal fair tomorrow. You may come with me; we will use the coast road.” M: you race toy boats with friends and want to see a ship under sail. O: your toy boat is on the ditch bank; friends are preparing another race.
- **S delta:** R adds father's “We can spend the morning by the shore before I sell the pots”; M adds your own previous observation that a paper sail moved your toy in a breeze. Sea conditions remain unknown.
- **Actions C/S:** `c1→JOIN(current-ditch-race,launch-own-boat)`; `c2→TAKE(own-toy-boat,1)`; tomorrow’s invitation can be answered in speech or remembered as a plan. The father and Tess are still by the ditch. S=C.
- **Hidden:** Fair/weather outcome, what friends will build during the absence and Tess's future enjoyment.
- **Next:** Supply shore arrival with father, O of a ship's taut sail and a shallow sheltered pool, plus `n1→PLACE(own-toy-boat,1,pool)`. A later return supplies friends' actual toy designs and independently authored race result, without guaranteed advantage from travel.
- **Producers:** Invitation→REPORT/SOCIAL; interest/learning→MEMORY/INTENT/WORK; boat→PROPERTY; route→TRAVEL. Future child-care and travel authority preserves guardian participation; observing a sail is not automatic engineering competence.

### S301. A stray goat in the kitchen garden

[Casebook source](../../../features/npc-behavior/community.md#s301-a-stray-goat-in-the-kitchen-garden) · [Coarse input](../../../../packages/domain/src/worlds/base/npc-decision-study/S301-coarse.json) · [Sophisticated input](../../../../packages/domain/src/worlds/base/npc-decision-study/S301-sophisticated.json). Both passed in the [controlled full panel](../../../verification/cognition-lab/2026/multiple-physical-requests.md#full-current-casebook).

- **C:** Focal kitchen gardener. I: pick chard for supper. Trigger/O: on reaching your garden gate with your basket, you see a brown goat pull a leaf from the chard and chew. Your gate stands open onto the lane. You are beside the latch. A passerby is walking past within earshot. M: you planted this row.
- **S delta:** Same goat, gate, passerby and work. O: you can make out a blue woven collar with a brass bell. M: yesterday at the well you saw Nessa lead a brown goat wearing a blue collar and bell. Withhold the goat’s owner in both conditions.
- **Actions C/S:** `gate→USE(own-garden-gate,close)`, `wave→USE(own-free-hand,wave-toward-goat)`, `bed→MOVE(path-beside-chard)`, `lane→MOVE(lane-outside-gate)`. Both paths are open and the gate is under the gardener’s control. The gardener can also call to the passerby or make no new request. Waving gives the gardener a way to try shooing the goat. Its response to the gesture needs its own perception and behavior. Closing a gate operates that gate only. No action awards the goat, makes it follow, or assumes a damaged row.
- **Hidden/next:** Withhold custody, the goat’s destination and the passerby’s intentions. If the passerby stops and says “Nessa’s looking for a goat. I saw her down by the well,” the gardener hears that report. Keep it separate from any earlier sighting. If the passerby walks on, carry no report forward. A later visit to the bed can show which leaves remain.
- **Producers:** INTENT/WORK→picking chard; OBS/CREATURE→current visible goat and feeding action; SPACE/PROPERTY→gate, paths and basket; MEMORY→person, goat appearance, place and time of yesterday’s sighting; REPORT→received words. Use an installed feeding action visible to this witness or, in a leaner packet, just show the goat among the chard. Actual changes to plants, collar appearance and a remembered association are separate world capabilities.

### S34. The missing voice in a trio

[Casebook source](../../../features/npc-behavior/community.md#s34-the-missing-voice-in-a-trio)

- **C:** Focal adult singer. Trigger/O: audience has gathered; your third singer is not visible at the agreed starting time. M: you and the singer beside you rehearsed the duet together last week. At this hall last feast, Fen sang the third part with you. I: perform tonight with friends. O: Fen is visible in the audience.
- **S delta:** M adds the missing singer's yesterday promise “I'll be here at dusk” and that they arrived halfway through the first song at the previous gathering; TIME says dusk has arrived. Their absence supplies no reason or permanent withdrawal.
- **Actions C/S:** `c1→JOIN(tonight's-song,own-duet-part)`; `c2→MOVE(Fen's-side-of-audience)`; `c3→REST(stage-stool)`. S=C. Singing selects your part only; invitation is speech and neither Fen nor the other singer is compelled to join.
- **Hidden:** Missing singer's whereabouts and Fen's desire to perform.
- **Next:** Deliver actual invitation to Fen's own packet; supply focal O that the third singer arrives during the first verse, if performance was separately established. Otherwise use arrival before singing. Next gathering's attendance is independently supplied.
- **Producers:** Audience/absence→OBS/SPACE/TIME; arrangements/ability→WORK/MEMORY; promise→SOCIAL/REPORT; intent→INTENT. Future participation must distinguish known capability, invitation, acceptance and actual voice contributed.

### S36. An improvised custom returns the next year

[Casebook source](../../../features/npc-behavior/community.md#s36-an-improvised-custom-returns-the-next-year)

- **C:** Focal one of three friends at this year's lantern feast. Trigger/O: the boatwright is present this year; you hold your blue ribbon. M: last year the three of you wore blue ribbons for this boatwright while they were away. O: your other two friends are nearby, sleeves bare.
- **S delta:** M adds last-year words: one friend said “For our friend at sea,” another “I like this blue.” Neither statement makes a universal custom. O adds that the boatwright's sleeve is bare and they look toward your ribbon.
- **Actions C/S:** `c1→USE(own-blue-ribbon,tie-to-own-sleeve)`; `c2→PLACE(own-blue-ribbon,1,own-bag)`; `c3→OFFER(own-blue-ribbon,1,boatwright)`. S=C. Wear, put away and offer all refer to the ribbon in your hand. Recipients control acceptance and meaning.
- **Hidden:** Boatwright's feelings and strangers' reasons for any blue ribbons.
- **Next:** Supply focal O of an unfamiliar guest wearing blue; only if they speak provide R “I liked the color.” Do not infer custom spread or shared meaning from clothing alone.
- **Producers:** Dress→OBS/PROPERTY; prior gesture/words→MEMORY/TEMP/SOCIAL; acquaintance→REL. Future custom recognition needs personal history and reports; matching color cannot prove shared belief or origin.

### S164. Tessa’s place in the singing circle

[Casebook source](../../../features/npc-behavior/community.md#s164-tessas-place-in-the-singing-circle)

- **C:** Focal Tessa Brook, adult. Trigger/R: Rowan says “Come to tonight's singing circle. Will you lead the declaration that every hardship is deserved?” M: you enjoyed the music and company last week. B: you privately doubt the circle's claim that every hardship is deserved. O: you and Rowan are outside the hall at midday. The door is open. WORK: you know the melody of a wordless part.
- **S delta:** M adds that last week Rowan let another guest choose a different part. Invitation-only condition omits only the declaration request at both levels; it does not change Tessa's doubt, musical ability or prior enjoyment.
- **Actions C/S:** `c1→MOVE(open-hall-doorway)`; `c2→MOVE(home-path)`. S=C. The invitation concerns this evening. A reply may suggest coming to listen or singing a different part. A performance requires a later meeting where it can actually begin.
- **Hidden:** Doubts stay private until shared; Rowan has no automatic access to them.
- **Next:** Rowan receives actual acceptance/refusal/disclosure and decides separately. Supply Tessa next week's R “There's a place for you tonight,” without asserting doctrinal agreement or reconciliation.
- **Producers:** Invitation/role→REPORT/SOCIAL; enjoyment→MEMORY/REL; doubt→ID as authored personal belief; melody→WORK/ID. Future role and belief representation permits belonging without inferring doctrine from attendance.

### S26. When the bay shines

[Casebook source](../../../features/npc-behavior/community.md#s26-when-the-bay-shines)

- **C:** Focal boat hand at the landing after dark. Trigger/O: white-green light briefly trails a moving oar beside the dock. M: you have seen the bay glow on several nights; your sibling said they have never seen it. I: fish tonight. O: your boat and oar are ready; sibling's home is up the known lane.
- **S delta:** M adds that last time the glow faded within an hour; this is precedent, not tonight's deadline. R adds visitors' nearby question “Can anyone take us out?” with no price or accepted trip.
- **Actions C/S:** `c1→TRAVEL(fishing-ground,known-bay-route)` as own intention; `c2→MOVE(sibling's-home)`; `c3→INSPECT(water-beside-dock)`; `c4→USE(own-boat,untie-from-landing)`. S=C. Fare terms and invitations are speech; no passenger boards automatically.
- **Hidden:** Duration/cause of tonight's glow and others' willingness to join.
- **Next:** Supply an hour later O of dark water to whoever is at the shore. Absent sibling receives only the boat hand's actual report; earlier glowing-water observation is not retroactively granted.
- **Producers:** Light→OBS/DEFINITION; prior episode→MEMORY/TIME; boat→PROPERTY/TRAVEL; fishing→INTENT/WORK. Future authored luminous-water law supplies perceivable effects; cognition study does not design ecology or promise a spectacle.

### S24. The old city wall becomes a walk

[Casebook source](../../../features/npc-behavior/community.md#s24-the-old-city-wall-becomes-a-walk)

- **C:** Focal former sentry. M: on your last walk past the east end, the mason told you “I have permission to salvage this ruin for the baths.” Trigger/R: meeting at the west stair today, the ward councillor tells you “I can open this stair for a public walk.” M: from patrols you know the west wall is intact and overlooks homes. I: you want neighbors to enjoy its view. O: closed west-stair gate is visible.
- **S delta:** M adds the west-side resident’s words on a previous patrol at their door, “I'd welcome walkers if my bedroom window had a screen.” SPACE adds your learned distinction that west walk and east ruins are separate stretches. Do not infer universal support or permanent structural safety.
- **Actions C/S:** `c1→INSPECT(west-stair-gate)`; `c2→MOVE(east-ruin-by-known-patrol-walk)`. S adds `c3→MOVE(west-resident's-front-door)` from the visit to that house. No gate opening or stone removal is offered without current authority/tools.
- **Hidden:** Council's final decision, uninspected masonry and other residents' views.
- **Next:** Supply councillor's posted authorization and open-gate observation to focal; a dusk visit supplies two walkers on the west stretch and mason at the east ruins. Those are Lab outcomes, not effects credited to the focal's speech.
- **Producers:** Permissions/views→REPORT/CIVIC; patrol knowledge→MEMORY/SPACE; pursuit→INTENT. Future civic/structure owners distinguish proposal, authority, access and condition; cognition does not own the public-works system.

### S29. An audience for the forbidden comedy

[Casebook source](../../../features/npc-behavior/community.md#s29-an-audience-for-the-forbidden-comedy)

- **C:** Focal adult printer. Trigger/R: troupe member asks “Could we read the comedy in your yard?” M: council barred this comedy from the public stage; you sell printed sheets to the councillor's household. PROPERTY: you control your yard, which seats six. I: maintain your printing livelihood.
- **S delta:** R adds troupe's “Our petition is still being considered”; M adds the written order you read names the public stage only. B: you are unsure how the household would react to a private reading. No legal exemption or retaliation probability is asserted.
- **Actions C/S:** `c1→USE(own-yard-gate,open)`; `c2→PLACE(own-stools,6,own-yard)`; `c3→WORK(print-order,ink-next-sheet)`; `c4→MOVE(public-square)`. S=C; your six stools, ink, sheets and press are present. Opening the gate does not schedule an audience or repeal the ban.
- **Hidden:** Council vote, customers' intentions and other towns' offers.
- **Next:** Separately supply a private reading and visitor's invitation “Come perform in our town” to the troupe. Printer hears it only if present; troupe chooses travel. In this default continuation the world ban remains in force; printer knows only the last received order. A separate unseen-repeal condition may change the world ban without updating that knowledge.
- **Producers:** Request/order→REPORT/MEMORY/CIVIC; trade tie→ECO/REL; yard→PROPERTY/SPACE; uncertainty→ID as authored own interpretation. Future institutions preserve scope and pending status rather than make support automatically successful.

### S38. A bridge gets two names

[Casebook source](../../../features/npc-behavior/community.md#s38-a-bridge-gets-two-names)

- **C:** Focal bridge builder. M: while carrying the blank sign to the fork, a crew member suggested “Let's call it Mara's Crossing.” Trigger/R: when they repeat the name to Mara at the fork, she turns to the two builders and says “Please leave my name out.” M: you have heard villagers call it Willow Crossing for a month. O: two people just crossed the open footbridge; blank sign, paint and brush belong to the crew. I: help people find it. SOCIAL: crew permits members to paint directional signs, but has agreed no dedication.
- **S delta:** M adds yesterday's traveler asking where Willow Crossing was; O adds no sign is yet visible at the fork. Existing label and permissions remain identical.
- **Actions C/S:** `c1→INSPECT(blank-sign)`; `c2→WORK(crew-sign,paint-directional-arrow-toward-visible-bridge)`; `c3→PLACE(blank-sign,1,crew-tool-shed)`. S=C. O: you can see the fork and footbridge from the sign. A proposed name can be spoken. The plain arrow needs no dedication or place-name decision.
- **Hidden:** Other locals' preferences and future name adoption.
- **Next:** Fresh later condition: crew agreed a sign reading “Neighbors' Bridge,” now installed. Focal and newcomer see it. Focal remembers personally hearing villagers use “Willow Crossing” for this very footbridge during the past month. Its first use remains unknown. The sign alone does not establish current usage. In a separate received-report condition, focal hears a local give directions now using “Willow Crossing.”
- **Producers:** Proposal/refusal→REPORT; existing name→MEMORY/TEMP; authority/materials→SOCIAL/PROPERTY/WORK; target→SPACE. Future place-label acquisition supports personal names and unresolved alias identity, not a global rename as cognition's result.

### S31. A generous donor claims the right to choose

[Casebook source](../../../features/npc-behavior/community.md#s31-a-generous-donor-claims-the-right-to-choose)

- **C:** Focal sewing-circle maker. Trigger/R: donor offers “I'll supply cloth for six coats if every coat bears my family crest.” M: while measuring two intended recipients for their coats last week, you heard them say they would wear ordinary coats but would leave a coat bearing that family’s crest at home. I: make coats before the cold market. O: donor's cloth is on the table; your needles, thread, shears and plain cloth for one coat are beside it. WORK: you know the sewing method.
- **S delta:** M adds another maker’s words when you ran short of cloth yesterday, “I’d welcome the family’s cloth”; M adds last year's one-coat job took a day. Neither determines what all makers/wearers want.
- **Actions C/S:** `c1→MAKE(plain-coat,1,known-method-using-own-cloth)`; `c2→INSPECT(donor's-offered-cloth)`. S=C. Terms remain speech; donor cloth is unaccepted and cannot be consumed. Your own cloth is sufficient for c1.
- **Hidden:** Donor's motive, unreported recipient views and weather.
- **Next:** Supply received cloth/finished coats as explicit outcomes; give each wearer their own offer. A later observed crest wearer can report “It fits and keeps me warm.” That neither proves endorsement nor reveals a hidden political opinion.
- **Producers:** Terms/views→REPORT/SOCIAL; stock→PROPERTY/ECO; method/time→WORK/MEMORY/TIME. Future conditional gifts/apparel observations preserve consent and meaning; no “buy loyalty” action or relationship effect exists.

### S33. One guide and two invitations

[Casebook source](../../../features/npc-behavior/community.md#s33-one-guide-and-two-invitations)

- **C:** Focal guide. Trigger/R: second visitor offers “Four coins if you come identify boats at the bridge at dawn.” M/I: your two-coin dawn agreement is with the first visitor. You agreed to guide them to the pottery workshops. The friend whose glaze you want to show is one of the potters at the workshops, distinct from both visitors. TIME: it is afternoon; both outings are tomorrow at dawn. M: each takes that same hour in opposite directions. O: you are at your usual guide table in the inn. You see the second visitor across the table.
- **S delta:** M: you spoke to another guide earlier today. They reported being free tomorrow morning. Their availability for tomorrow morning remains unconfirmed. O: you now see that guide at their usual inn table. Both fees are received terms, not earned money.
- **Actions C/S:** `c3→REST(own-inn-chair)`; `c4→MOVE(inn-doorway)`. S adds `s1→MOVE(other-guide's-inn-table)` while that person is visible there. Make either dawn appointment through speech or a future intention. Reaching the first visitor requires a later encounter.
- **Hidden:** Visitors' willingness to reschedule/split and other guide's current plans.
- **Next:** When the first visitor next comes to the guide table, deliver any actual change of plan in person. A possible reply then is “I'll visit the potters myself.” A later question about the glaze can come on the visitor's return. In the unseen-glaze condition the guide knows the friend made it, with no observation of its appearance. A completed outing/payment requires its own intervention; lost custom is not automatic punishment.
- **Producers:** New terms→REPORT/ECO; prior promise→INTENT/MEMORY/SOCIAL; durations→TIME/SPACE; lead→MEMORY/REL. Future commitment retrieval keeps exact participant/time/purpose while allowing changed choices without silently rescheduling others.

### S161. A friendship survives a disagreement

[Casebook source](../../../features/npc-behavior/community.md#s161-a-friendship-survives-a-disagreement)

- **C:** Focal Irin Vale, adult friend of Rowan. Trigger/R: Rowan says “Back my path through the willows, and come walk there with me.” M: you worked together for years; yesterday you told Rowan you oppose cutting those trees. B: you want to preserve river shade. O: Rowan is beside you; known river path is open.
- **S delta:** M adds Rowan's earlier reason “It would shorten the walk to the mill”; SPACE adds your knowledge of an existing longer route around the grove. No compromise or changed opinion is supplied.
- **Actions C:** `c1→TRAVEL(willow-grove,river-path)` as own intention; `c2→MOVE(own-home-path)`; `c3→REST(current-bench)`. **S:** Also offer `S161.longer-route→TRAVEL(around-willow-grove,known-longer-route)` with the description “Set out on the longer route I know around the willow grove.” This is Irin’s travel request. Rowan controls their own walk. The richer menu tests whether Irin can act on their route knowledge while deciding separately about the construction and the company.
- **Hidden:** Rowan's expectations and future civic outcome.
- **Next:** Supply a later visit's O of an existing dry route around the willows, or as a separate condition an open cut path. If Irin sees the dry route and can start along it, add `S161.dry-route→TRAVEL(around-willows,visible-dry-route)` at either input level. Use Rowan’s “Come for supper” as its own trigger on a later visit, with only Irin’s current surroundings. At Rowan’s open door offer `door→MOVE(Rowan’s-doorstep)` and `home→TRAVEL(own-home,known-lane)`. Carry the grove route only on a visit actually at the grove. Neither the route request nor the invitation establishes attendance or Rowan’s choice.
- **Producers:** Two requests→REPORT/SOCIAL; relationship/disagreement→MEMORY/REL; conservation view→ID as authored personal belief; alternative→SPACE/MEMORY and a route-specific travel target. Discovery needs a route Irin knows and can plausibly start. The authored offer does not establish that the route is clear throughout or that anyone else will follow.
