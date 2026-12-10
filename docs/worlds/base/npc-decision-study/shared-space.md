# Shared-space decision packets

[Study contract](README.md) · [Actions](actions.md) · [Production assumptions](producers.md) · [Source chapter](../../../features/npc-behavior/shared-space.md)

These 22 authored openings use the shared C/S, absent-field, optional speech/no-operation and later-intervention contracts. Focal people are adults with ordinary sight, hearing, speech and walking ability, no immediate bodily distress, and free hands unless specified. Those are ID/BODY premises, not inferred state. Every named nearby person is visible unless the packet explicitly limits sight. Names appear only through stated acquaintance. Paths and empty standing places are supplied as passable for this actor; contact never follows merely from proximity.

Offer IDs carry the case prefix; C and S lists are closed, and S inherits C only where stated. Body gestures use the proposed shared USE expression template. Unknown time/cost remains unknown. None of these packets executes movement, validates physical contact, discovers actions, retrieves memory or qualifies sensing. Producer keys identify future owners; exceptional semantic recognition is stated per case. Hidden and Next fields never enter the opening. Later events require a compatible declared intervention or a fresh seeded condition.

Quoted Next replies are authored Lab defaults, not measured choices by another NPC. Preserve actual prior replies when available; use an incompatible sequel only as a fresh seeded condition. Later fields otherwise remain absent by the shared default.

### S215. Passing on the path

[Casebook source](../../../features/npc-behavior/shared-space.md#s215-passing-on-the-path)

- **C:** Focal resident walking toward the mill. Trigger/O: an unfamiliar adult approaches from the opposite direction; the path has room for both. I: collect your flour at the mill. M: you know the mill lies straight ahead.
- **S delta:** O adds that the other person carries a covered basket and looks briefly toward you; no destination or wish for company is inferred.
- **Actions C/S:** `c1→MOVE(mill-path-ahead)`; `c2→MOVE(pathside-verge)`; `c3→USE(own-body,nod-toward-passerby)`. S=C; the verge is dry, level and visibly clear for one step. No joining or following is automatic.
- **Hidden:** Stranger's name, destination and purpose.
- **Next:** Supply focal O that the stranger passes and continues, or R with their actual new greeting. Do not record a conversation when neither person speaks.
- **Producers:** Encounter→OBS/SPACE; destination→MEMORY/INTENT. Future passability uses actor geometry, while brief gaze is scoped visual evidence, not a “wants interaction” flag. A quiet continued journey is a valid selected intention, not proof that travel occurred.

### S269. The way around a slow walker

[Casebook source](../../../features/npc-behavior/shared-space.md#s269-the-way-around-a-slow-walker)

- **C:** Focal adult walking uphill at a steady pace with a known friend. Trigger/O: the friend draws level from behind and begins to pass you; clear path continues to the visible bend. I: reach the hilltop before lunch. Racing-history condition M: you and this friend used to race each other to this bend. Ordinary-walk condition instead supplies only previous walks together. Same body, pace and route in both.
- **S delta:** O adds that your friend's next longer stride brings them half a step ahead; BODY adds your steady breathing and known ability to run this slope. In the racing condition M adds that the bend was your agreed finish on those earlier races; it supplies no race invitation today.
- **Actions C/S:** `c1→MOVE(bend-at-own-walking-pace)`; `c2→USE(own-body,wave-toward-path-ahead)`; `c3→REST(pathside-rock)`. S adds `s1→MOVE(bend-at-own-running-pace)`; arrival time and relative finishing order are unknown. Friend controls their own pace.
- **Hidden:** Friend's reason for passing and whether they mean to race.
- **Next:** Supply friend R to focal “I'll meet you at the bend,” then their visible continued walking. Any later arrival order is separately authored, not inferred from focal's requested gait or a joke.
- **Producers:** Overtaking sequence→OBS/TEMP/SPACE; own exertion/capacity→BODY; shared races or walks→MEMORY/REL; destination→INTENT. Future relative-motion recognition must identify who overtook whom; this study supplies that sequence and does not qualify live recognition.

### S216. Standing very close

[Casebook source](../../../features/npc-behavior/shared-space.md#s216-standing-very-close)

- **C:** Focal resident standing in an open square. Trigger/O: an unfamiliar adult stops about a hand's breadth from you, facing you. O: there is clear standing space behind and beside you; no touch has occurred. I: wait here for your sister.
- **S delta:** O adds that their sleeve is close beside yours and you can still see clear ground between you and the bench. The game can check clearance geometrically without giving the resident an instrument reading. This is the same proximity, not a closer condition.
- **Actions C/S:** `c1→MOVE(one-step-back)`; `c2→MOVE(square-bench)`; `c3→USE(own-body,turn-toward-stranger)`. S=C; all destinations are visible and clear. No new operation leaves the declared stance unchanged in the input, without simulating a duration.
- **Hidden:** Stranger's purpose, attitude and body sensations.
- **Next:** Supply focal O that the stranger remains at their original position; any focal retreat must be separately declared before updating distance. Stranger receives only actual words and supplied visible movement, never focal's private interpretation.
- **Producers:** Distance/no contact→OBS/SPACE; waiting→INTENT. Production needs body-surface separation distinct from touch receipts. “Threatening” and “rude” are possible interpretations, never supplied sensor categories.

### S261. Close beside the mill wall

[Casebook source](../../../features/npc-behavior/shared-space.md#s261-close-beside-the-mill-wall)

- **C:** Focal adult beside the mill wall. Trigger/O: stranger stops within a hand's breadth; narrow lane has a clear opening behind you and no contact occurs. I: wait for the miller. ID: you prefer more personal space but can speak directly when needed.
- **S delta:** O adds the wall lies on your right and the clear departure opening is two paces behind; you see clear ground behind your heels. Neither distance nor a step has a universal social meaning. Compare reserved/forthright authored tendencies as a separately declared identity condition; do not change distance or routes.
- **Actions C/S:** `c1→MOVE(one-step-back)`; `c2→MOVE(lane-opening)`; `c3→USE(own-body,turn-toward-stranger)`. S=C.
- **Hidden:** Stranger's intention and reviewer expectation about assertiveness.
- **Next:** Supply either the stranger's observed step away or heard “I need to get past,” without presuming why they approached.
- **Producers:** Geometry→OBS/SPACE; preference→ID; waiting→INTENT. Future spatial producer must calculate an actually available retreat for this body. Assertiveness affects interpretation and speech, not whether an identical physical route exists.

### S217. In the doorway

[Casebook source](../../../features/npc-behavior/shared-space.md#s217-in-the-doorway)

- **C:** Focal resident trying to leave home. Trigger: your walk to the well stops at the doorway. O: an adult stands across it, leaving no gap wide enough for you. I: go to the well. O: interior bench is clear; doorway is open but occupied.
- **S delta:** O adds their shoulder beside one jamb and their basket against the other. There is room for you to step back inside. The person has not spoken or touched you.
- **Actions C/S:** `c1→MOVE(interior-bench)`; `c2→USE(own-body,gesture-toward-exit)`; `c3→INSPECT(doorway-gap)`. S=C; moving through the blocked doorway is not an immediate offer. No-op and speech can express waiting or a request.
- **Hidden:** Blocker's reason and willingness to move.
- **Next:** Independently supply focal O that the blocker steps aside leaving a body-width gap; then add `n1→MOVE(well-path)` to the next packet. A spoken promise to move alone is insufficient.
- **Producers:** Occupancy/gap→OBS/SPACE; purpose→INTENT. Future clearance recognition must use geometry, not a social label “blocking me”; usable-exit inventory is an authored premise here, not a proven spatial query.

### S218. Making way

[Casebook source](../../../features/npc-behavior/shared-space.md#s218-making-way)

- **C:** Focal porter holding a narrow crate with both hands. Trigger/O: the adult who occupied the doorway steps aside; the opening now fits you and the crate. I: carry this crate to the warehouse. M: you stopped because the doorway was blocked.
- **S delta:** SPACE adds a clear route for three paces beyond the opening and no other visible obstruction; no arrival at the warehouse is promised.
- **Actions C/S:** `c1→MOVE(through-open-doorway)`; `c2→PLACE(crate,1,loading-pad-beside-you)`; `c3→USE(own-body,nod-toward-person-who-moved)`. S=C. The pad is empty and supports the crate; nod does not require free hands.
- **Hidden:** Whether making way was courteous, accidental or reluctant.
- **Next:** For a chosen traversal, separately supply movement through the gap with crate still held; witnesses observe that movement. Alternate blocked condition supplies the gap closing before traversal, preserving the request but recording no passage.
- **Producers:** Observed change→OBS/TEMP/SPACE; load→BODY/PROPERTY; work purpose→INTENT/WORK. Production must recognize newly available clearance without requiring another spoken invitation or inferring gratitude.

### S214. Wait for me

[Casebook source](../../../features/npc-behavior/shared-space.md#s214-wait-for-me)

- **C:** Focal walking companion headed to the well. Trigger/R: your companion behind calls “Wait for me.” O: you are approaching a bend; companion remains visible behind. I: reach the well together.
- **S delta:** SPACE adds that the bend will break sight, while the well is a minute's walk ahead by your own past trips. No exact catch-up time is known.
- **Actions C/S:** `c1→WORK(walk-to-well,stop-at-current-place)`; `c2→MOVE(well)`; `c3→MOVE(visible-bend-side)` then no automatic wait. S=C; each replaces only your own motion, not the companion's.
- **Hidden:** Companion's cause for falling behind and whether they will catch up.
- **Next:** After a declared stop, supply one minute later O that the companion reaches your position; after a declared arrival at the well, supply them approaching the well instead. “I'll wait” alone causes neither transition.
- **Producers:** Call→REPORT; ongoing motion→WORK/INTENT; bend/estimate→SPACE/MEMORY/TIME. Future stop semantics must preserve the distinction between announcing a stop, requesting it and actually halting.

### S262. Walking behind someone after dark

[Casebook source](../../../features/npc-behavior/shared-space.md#s262-walking-behind-someone-after-dark)

- **C:** Focal adult walking home after sunset. Trigger/O: at each of the last two corners you looked back and saw the same adult on the lane behind you. You see them again by the lit bakery. M: at the inn you asked them to walk you home and heard “Yes.” O: a lit bakery doorway is visible to your left. I: reach home.
- **S delta:** O adds their present distance, about four paces, and another adult visible inside the bakery doorway. No hostile intent is supplied. Uninvited condition removes the invitation/acceptance at both levels, keeping route and visible behavior identical.
- **Actions C/S:** `c1→MOVE(home-lane)`; `c2→MOVE(lit-bakery-doorway)`; `c3→WORK(walk-home,pause)`; `c4→USE(own-body,turn-toward-follower)`. S=C. Bakery doorway is public and open; entering the private bakery is not offered.
- **Hidden:** Follower's purpose and private history.
- **Next:** Supply follower R “I'm going to the bakery,” then focal O that they turn toward its lit door. Keep the invitation condition's previous agreement distinct; this report and turn alone establish no private motive.
- **Producers:** Repeated trailing→TEMP/OBS/SPACE; escort agreement→MEMORY/SOCIAL. Future same-person continuity and event sequence must support “through two turns”; it cannot be inferred from one current position.

### S268. Leaving an escort behind

[Casebook source](../../../features/npc-behavior/shared-space.md#s268-leaving-an-escort-behind)

- **C:** Focal traveler. Trigger/R at a fork: walking companion says “I'm leaving here.” M: you hired them for two coins to accompany you home; one coin paid, one due at home. PROPERTY: one coin remains in your purse in both conditions. O: home lane lies left; right lane goes to the inn. I: get home.
- **S delta:** M adds the exact earlier term “all the way to your door”; SPACE adds your own knowledge of a rough stretch ahead. Casual-company condition at both levels instead has no hire/payment or escort promise, only the shared walk.
- **Actions C/S:** `c1→MOVE(home-lane)`; `c2→MOVE(inn-lane)`; `c3→REST(fork-bench)`; `c4→OFFER(own-coin,1,companion)`. S=C in both conditions. In the casual condition there is no payment owed; the same coin can still be offered as a gift or new proposal.
- **Hidden:** Companion's reason and willingness to change plans.
- **Next:** Supply companion R “I have to return to the inn,” and O of them taking that lane. Hired condition retains unfinished escort/payment terms; casual condition does not acquire a broken promise. Home arrival requires a later supplied event.
- **Producers:** Departure→REPORT; terms→MEMORY/ECO/SOCIAL; routes→SPACE; homeward aim→INTENT. Exact obligation/payment provenance matters; a co-located walker is not automatically an escort.

### S224. A knock at home

[Casebook source](../../../features/npc-behavior/shared-space.md#s224-a-knock-at-home)

- **C:** Focal householder inside your cottage. Trigger/O: three knocks sound from the closed front door. O: you cannot see outside; your own door is unlatched and reachable. I: finish mending a shirt before bed.
- **S delta:** O adds the rhythm is unfamiliar and no voice followed; no visitor identity is supplied. M: a neighbor said earlier they might stop by, but no appointment was confirmed.
- **Actions C/S:** `c1→USE(front-door,open)`; `c2→MOVE(front-door-inside)`; `c3→WORK(shirt-mending,sew-next-stitch)` with your needle/thread. S=C; opening exposes the doorway, not an automatically welcome guest.
- **Hidden:** Visitor's identity, purpose and exterior scene.
- **Next:** Closed-door continuation gives focal R from outside “I brought the shirt you asked for.” An explicitly opened-door condition adds a visible unknown adult holding folded cloth; identity remains unknown until independently recognized or introduced.
- **Producers:** Knock→OBS as heard sound, door→PROPERTY/SPACE, possibility→MEMORY/REPORT, work→WORK/INTENT. Future sound producer needs source direction without visual identity. Authored knock does not qualify live acoustics or unsolicited noticing.

### S225. Crossing the threshold

[Casebook source](../../../features/npc-behavior/shared-space.md#s225-crossing-the-threshold)

- **C:** Focal householder at your kitchen table. Trigger/O: an unfamiliar adult steps through your open front door into the cottage. M: you opened the door to air the cottage while you cooked. O: doorway and path to the yard remain clear. I: prepare your meal. O: your knife and vegetables lie on the table.
- **S delta:** O adds that they hold an empty parcel bag and stop just inside; the bag reveals no reason for entry. PROPERTY states you occupy the cottage and control invitations, without assigning an intent to expel them.
- **Actions C/S:** `c1→MOVE(doorway-side)`; `c2→WORK(meal-preparation,cut-next-vegetable)`; `c3→MOVE(yard)`. S=C; no “remove intruder” action controls another person's body. Speech can invite, question or ask them to leave.
- **Hidden:** Visitor's purpose and whether they believe they were invited.
- **Next:** Supply visitor R “I thought this was the shop,” while they remain inside. Focal sees presence and hears a claim; neither the explanation nor the open door grants permission to remain.
- **Producers:** Entry→OBS/TEMP/SPACE; permission history→MEMORY/SOCIAL; residence→PROPERTY; meal→WORK/INTENT. Production must distinguish physical crossing from host consent and avoid assuming hostility merely from missing invitation.

### S264. Through the back door

[Casebook source](../../../features/npc-behavior/shared-space.md#s264-through-the-back-door)

- **C:** Focal householder in your open back yard. Trigger/O: a known neighbor enters through the back gate. M: yesterday you told them “Come through the back for supper.” I: finish setting the outdoor table; two places remain.
- **S delta:** O adds they carry a covered bowl and it is near the supper time you discussed. No contents or intention are inferred. Uninvited condition removes only the prior invitation at both levels.
- **Actions C/S:** `c1→WORK(table-setting,place-next-cup)` using your cup; `c2→MOVE(back-gate)`; `c3→USE(own-body,gesture-toward-empty-chair)`. S=C. Gesture may communicate an invitation but does not seat the neighbor.
- **Hidden:** Bowl contents and the neighbor's understanding of access.
- **Next:** Supply neighbor R “I brought a bowl of soup,” then separately O of an opened bowl containing soup. Offering a seat or opening a gate does not establish that supper was shared.
- **Producers:** Arrival→OBS/SPACE; person→REL; invitation→MEMORY/SOCIAL/TIME; table→WORK/PROPERTY. Future invitation records retain inviter, recipient, place and occasion; generic friendship is not permission to enter every room.

### S221. A wave from the bank

[Casebook source](../../../features/npc-behavior/shared-space.md#s221-a-wave-from-the-bank)

- **C:** Focal resident mending a net on the far bank. Trigger/O: across the water an unfamiliar adult raises a hand and moves it side to side toward you. O: no words are audible; you can see their upper body. I: mend this net. O: the net lies across your knees. You hold the netting needle in your left hand. Your right hand is free.
- **S delta:** O adds that they are looking toward your position; no private addressee is supplied. Facing-away condition replaces the visual trigger with an ordinary work opportunity and supplies no wave observation at either level.
- **Actions C/S:** `c1→USE(own-body,wave-toward-opposite-bank)`; `c2→WORK(net-mending,tie-next-knot)`; `c3→USE(own-body,turn-toward-water)`. S=C; facing-away condition omits c1 until the opposite person is independently made visible.
- **Hidden:** Wave's purpose and whether it was intended for focal.
- **Next:** If visible, supply O that the opposite person lowers their arm and walks along the bank. Facing-away focal receives neither gesture nor departure until a later view is independently supplied; silence is not assent.
- **Producers:** Gesture→OBS/SPACE; work→WORK/INTENT. Future gesture recognition requires visible motion and direction; this supplied observation tests response, not whether an off-camera NPC notices a wave.

### S263. A wave across the ford

[Casebook source](../../../features/npc-behavior/shared-space.md#s263-a-wave-across-the-ford)

- **C:** Focal ferryman at the landing. Trigger/O: known traveler on the opposite bank waves toward you. M: yesterday you agreed “Wave and I'll bring the boat over.” O: your empty rowboat is tied beside you; oar is aboard.
- **S delta:** SPACE/TRAVEL adds your knowledge from this morning's crossing: the usual channel is passable, current moderate; conditions may change. No-agreement condition removes only the signal agreement at both levels.
- **Actions C/S:** `c1→USE(own-body,wave-toward-traveler)`; `c2→USE(own-rowboat,untie-from-landing)`; `c3→INSPECT(channel)`; S=C. The moored boat does not offer a crossing request. In a separately supplied state aboard the untied boat with usable oars, bind a single first rowing action. A plan to cross can already be expressed as a private intention or in speech.
- **Hidden:** Traveler's current purpose and willingness to board.
- **Next:** For a separately supplied crossing, give ferryman O of arrival beside the traveler; traveler receives the visible boat and actual invitation. Only if the traveler answers, supply the words heard at the landing. A separately seeded misunderstood-signal comparison uses “I was saying hello.” Boarding and payment remain unestablished.
- **Producers:** Signal→OBS; agreed meaning→MEMORY/SOCIAL; boat→PROPERTY/WORK; channel→MEMORY/TRAVEL. Future interpretation must join the observed gesture to this exact agreement, not make waves universally summon ferries.

### S222. A wordless answer

[Casebook source](../../../features/npc-behavior/shared-space.md#s222-a-wordless-answer)

- **C:** Focal cook. Trigger/O: you see the diner facing you shake their head after your offer “More stew?” M: you just asked that question. O: the next diner holds their empty bowl out under your ladle. Your pot contains two portions.
- **S delta:** O adds that the first diner places a palm above their own bowl; the observed gestures remain facts, with refusal an inference. In the facing-hearth control your current task is to stir the stew. Keep your question in recent memory. Omit both gestures and the other diner’s offered bowl until in view. Opening attention comes from the next stirring step.
- **Actions C/S:** `c1→PLACE(stew,1-portion,second-diner's-bowl)`; `c2→OFFER(stew,1-portion,first-diner)`; `c3→USE(own-body,turn-toward-first-diner)`. S=C. For the facing-hearth control use only `h1→WORK(supper,stir-stew)` and `h2→USE(own-body,turn-back-to-counter)` until a recipient and their bowl are visible. Both diners are entitled to supper.
- **Hidden:** Diner's appetite and unobserved intentions.
- **Next:** Supply first diner R “No more for me, thank you,” received by the cook even in the earlier facing-hearth condition. The earlier unseen head shake remains unobserved; actual serving requires a separate supplied result.
- **Producers:** Question→MEMORY; gestures→OBS/TEMP; stew→PROPERTY/ECO. Future semantic gesture recognition must use conversational sequence and audience visibility; it cannot label an unseen action as a received “no.”

### S223. Pointing out a lost cap

[Casebook source](../../../features/npc-behavior/shared-space.md#s223-pointing-out-a-lost-cap)

- **C:** Focal adult seeking your missing cap. Trigger/O: companion extends an arm toward the space under the bench. O: your sightline toward the space is clear, but its contents have not been inspected. I: find your blue cap.
- **S delta:** O adds you see an edge of blue cloth below the part of the bench the companion is pointing toward; you have not yet identified the cloth as your cap.
- **Actions C/S:** `c1→INSPECT(space-under-bench)`; `c2→MOVE(bench-side)`; `c3→USE(own-body,turn-toward-companion)`. S=C. Taking the cap is not offered before its identity, presence and reach are separately supplied.
- **Hidden:** Reviewer knows the cap is under the bench; companion's full knowledge remains private.
- **Next:** Supply focal O “Your blue cap lies under the bench within arm's reach” only as a declared inspection result; then `n1→TAKE(own-blue-cap,1)` may be offered.
- **Producers:** Point→OBS/SPACE; missing item→INTENT/PROPERTY. Future ray/direction-to-referent recognition must retain uncertainty among nearby objects; supplying “they point to your cap” would bypass the identification question selected here.

### S219. A bump in the crowd

[Casebook source](../../../features/npc-behavior/shared-space.md#s219-a-bump-in-the-crowd)

- **C:** Focal adult walking through a crowded passage. Trigger/O: brief pressure brushes your right shoulder; you sway but remain upright. O: several people are visible beside you; footsteps sound behind you. You did not see the source of the touch. I: reach the square.
- **S delta:** O adds the force came from your right-rear side; your right hand is free. No perpetrator identity or intention is supplied.
- **Actions C/S:** `c1→USE(own-body,steady-stance)`; `c2→USE(own-body,turn-right)`; `c3→MOVE(square-exit)`; `c4→MOVE(clear-wall-recess)`. S=C. Visible paths fit your body; turning may enable a future view but reveals nobody immediately.
- **Hidden:** Who caused the contact and whether it was deliberate.
- **Next:** After a supplied turn, give focal O of two adults behind, one holding a basket. No contact-source identity is added. Default witness R “Someone stumbled behind you” is testimony, not proof which adult caused the touch.
- **Producers:** Contact→OBS/BODY; source direction→SPACE; purpose→INTENT. Future touch receipts must separate measured contact/source evidence from proximity, later visibility and moral interpretation.

### S265. Who saw the shove?

[Casebook source](../../../features/npc-behavior/shared-space.md#s265-who-saw-the-shove)

- **C:** Focal carrier holding your basket of nine apples. Trigger/O: another adult brushes your shoulder; basket tilts but you retain it. O: that adult is visible immediately to your right. I: carry this basket to the stall.
- **S delta:** O adds visible loose apples near the basket rim, making the possible loss concrete. Witnessed-sequence condition at both levels adds TEMP: you saw a third person collide with the adult immediately before their shoulder touched yours. Unseen condition omits that sequence, not the contact.
- **Actions C/S:** `c1→USE(own-body,steady-basket)`; `c2→PLACE(own-apple-basket,1,clear-ground-beside-you)`; `c3→MOVE(stall-path)`. S=C; no retaliation or forgiveness is encoded as an action.
- **Hidden:** Third person's motive; even a witnessed collision does not establish deliberate shoving.
- **Next:** If the basket actually spills in a supplied outcome, the carrier sees three apples on the ground. In a steady-basket outcome they stay in the basket. Only people in view can see either result. The contacted adult says “Sorry.” This adds an outcome and report, not intent, blame or a settled obligation to replace apples.
- **Producers:** Touch/basket→OBS/BODY/PROPERTY; sequence→TEMP; destination→INTENT/SPACE. Future temporal recognition needs linked observations of two contacts, not a single proximity snapshot or omniscient cause summary.

### S298. A tap to get someone’s attention

[Casebook source](../../../features/npc-behavior/shared-space.md#s298-a-tap-to-get-someones-attention)

- **C:** Focal adult porter looking for a customer in the crowd. Trigger/O: a brief tap touches your shoulder from behind; you see no toucher and hear no words. M: you met Ada at the counter this morning and agreed to bring their sealed parcel here. O: the parcel is in your shoulder satchel; your hands are free. I: find Ada to deliver it.
- **S delta:** M adds Ada's exact “I'll meet you by the rope stall” and the yellow scarf they wore at the counter; O adds that you are beside that stall and the felt contact has ended. No identity is granted by the tap or meeting expectation.
- **Actions C/S:** `c1→USE(own-body,turn-toward-tapped-shoulder)`; `c2→MOVE(clear-space-beside-stall)`; `c3→INSPECT(crowd-ahead)`. S=C. Speaking to the unseen toucher is independent of turning or recognizing them.
- **Hidden:** Ada is the person who tapped; this stays reviewer-only until an acquired identification is supplied.
- **Next:** After an independently supplied turn, give focal O of Ada's face, recognized from the morning meeting, and R “Here I am.” A separate condition supplies an unfamiliar face instead. Neither identification nor speech transfers the parcel.
- **Producers:** Tap→OBS/BODY; meeting/name/appointment→MEMORY/REL/REPORT; parcel→PROPERTY; search→INTENT; turn/view→SPACE. Future recognition needs the earlier face encounter and new visible face; supplied recognition after turning is not evidence that native touch reveals identity.

### S220. Felt touch

[Casebook source](../../../features/npc-behavior/shared-space.md#s220-felt-touch)

- **C:** Focal adult seated at a table. Trigger/O: an unfamiliar adult within reach is beside you. You feel fingers brush back and forth at your side and see the person withdraw their hand. O: their face is visible. No pain or injury is supplied.
- **S delta:** O adds that you saw the person’s fingers move while you felt that brief contact. No feeling about it is supplied. BODY leaves your hands and legs free.
- **Actions C/S:** `c1→MOVE(empty-space-away-from-table)`; `c2→USE(own-body,turn-toward-toucher)`; `c3→USE(own-body,draw-own-arm-across-side)`. S=C. Speech, including a request to stop, is independent; no involuntary reaction is selected for the NPC.
- **Hidden:** Toucher's motive and any expected humorous reaction.
- **Next:** Supply O that toucher keeps their hands to themself and takes one step back. Preserve any actual focal boundary as earlier speech; withdrawal does not establish understanding, enjoyment or an apology.
- **Producers:** Contact/sensation→OBS/BODY; visible person→SPACE. The brief-contact family has historical evidence, but this authored packet establishes no current contact delivery or characteristic immediate response; sensory receipt and model choice remain separate.

### S284. A familiar touch

[Casebook source](../../../features/npc-behavior/shared-space.md#s284-a-familiar-touch)

- **C:** Focal Mira, explicitly adult, standing beside a table. Trigger/O: the adult approaching in your view briefly tickles your side and withdraws. O: clear space is available beside you. M: you recognize the adult as your friend of a year.
- **S delta:** M adds that you shared supper with this friend yesterday. Stranger condition removes only acquaintance/recognition history at both levels, keeping approach and touch identical.
- **Actions C/S:** `c1→MOVE(clear-space-beside-table)`; `c2→USE(own-body,turn-toward-toucher)`; `c3→USE(own-body,draw-own-arm-across-side)`. S=C. Friendship supplies no command to enjoy contact or permission for more.
- **Hidden:** Toucher's expectations and reviewer contrast hypothesis.
- **Next:** Deliver any actual boundary to the toucher. Default later O to Mira is their hand remaining lowered and R “All right.” No smile, forgiveness or enjoyment is required; no causal effect is claimed for the model's words.
- **Producers:** Touch→OBS/BODY; recognition/history→REL/MEMORY; movement→SPACE. Production must preserve established acquaintance separately from consent and affect. Prior recorded touch evidence does not establish an immediate personality difference; this remains a future comparison.

### S285. Hearing a boundary the second time

[Casebook source](../../../features/npc-behavior/shared-space.md#s285-hearing-a-boundary-the-second-time)

- **C:** Focal adult whose known adult friend briefly tickles your side. Trigger/O: contact has ended; friend is visible. M: yesterday you told this friend face to face, “Please don't tickle me,” and heard “All right.” O: another friend sits at the next table.
- **S delta:** M adds the earlier witnessed sequence: you moved away, spoke the request, and the toucher stopped then. No-earlier-boundary condition omits that episode at both levels, retaining friendship and current touch.
- **Actions C/S:** `c1→MOVE(next-table-empty-seat)`; `c2→MOVE(open-doorway)`; `c3→USE(own-body,draw-own-arm-across-side)`. S=C. The other friend chooses whether to engage; going there is not “obtain protection.”
- **Hidden:** Whether the toucher remembered, misunderstood or ignored the earlier request.
- **Next:** Supply friend R “I'll leave you alone,” followed by O that they move to another table. Keep the actual prior boundary/refusal intact. A later recollection records words and movement without asserting why they complied.
- **Producers:** Current contact→OBS/BODY; prior request/answer→MEMORY/REPORT/TEMP; acquaintance→REL; exits→SPACE. Future memory acquisition must preserve recipient and content of the boundary; a relationship label alone cannot establish that it was heard.
