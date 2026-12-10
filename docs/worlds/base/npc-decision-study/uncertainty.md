# Controlled decisions: uncertainty

[Study contract](README.md) · [Action families](actions.md) · [Production assumptions](producers.md) · [Source chapter](../../../features/npc-behavior/uncertainty.md)

These are authored decision inputs, not native scenes. `C` is the coarse packet; `S` refines its representation without changing circumstances unless a condition explicitly says otherwise. O/R/M/B/I mean observation, report, recollection, belief and intention. Each focal person's stated disposition is authored ID; stated health/capacity is BODY. Other slots are absent unless supplied. Action IDs are local to the case and map to the shared families; quantities, targets and known requirements below are authored bindings. Unspecified time, cost and success remain unknown. Speech is independent; no action or speech is required. Supplied next updates go only to the named recipients. Producer keys reference the shared audit, not working integrations.

All requirements in **Actions C/S** bind both sets; S exposes their finer descriptions without changing their underlying availability unless stated. Other S additions are explicitly extra acquired information about the same circumstances. Action/body/ownership premises written there are authored packet fields, not facts inferred from a title. Named cast references identify the source of the listed facts only; no additional biography is implicitly loaded. A next update is a declared Lab intervention, never an automatic effect of selecting an action; incompatible outcomes are separate seeded conditions.

### S202. Has the ferry gone?

[Source](../../../features/npc-behavior/uncertainty.md#s202-has-the-ferry-gone)

**C packet:** focal quay worker, practical and candid adult, uninjured; trigger: traveler asks whether the ferry left. R: traveler → worker, now, that question. O: worker sees the ferry alongside now. I: finish loading a crate. **S delta:** Information refinement: worker also sees the gangplank down and mooring rope attached now; these are current ferry observations, not a schedule. Same person, crate and question. Below-deck condition instead supplies M: worker went below deck ten minutes ago. O: the hold wall and open stair are visible from the crate. Remove berth observations and the immediate berth inspection. The traveler asks the question at the hatch within earshot.

**Actions C/S:** `look` → INSPECT(ferry berth); `load` → WORK(crate loading, lift the next crate); `quay` → MOVE(open quay edge). S binds the berth visible from that edge and the same crate already beside the worker; no timetable lookup is invented. In the hold replace `quay` with `steps→MOVE(hatch_steps)`. Only a later sightline to the berth can ground a new ferry observation. Continuing work leaves speech available.

**Hidden/next:** Departure while unseen stays hidden. If the worker has since lost sight of the berth while carrying a crate inside, a fresh view on returning can show the berth empty and the mooring rope on the quay; traveler receives nothing until worker speaks. This is an authored inspection outcome, not execution or proof of departure time. **Producers:** R→REPORT; sight/time→OBS/TIME; loading→WORK. Ferry identity and departure inference need TRAVEL/DEFINITION: current body sight exists, service schedules and vessel-departure semantics are future transport-owner work. A named eyewitness report is a separate condition, never a global schedule fact.

### S253. Where is the ferryman?

[Source](../../../features/npc-behavior/uncertainty.md#s253-where-is-the-ferryman)

**C packet:** focal landing keeper, attentive adult who prefers dependable directions, uninjured; trigger: visitor asks where the ferryman went. R: visitor → keeper, now, the question. M: keeper saw the ferryman arrive at the next quay earlier this morning. I: tend the landing. **S delta:** Information refinement: the arrival recollection is ten minutes old; keeper recognized the ferryman stepping off a boat onto North Quay. Current view toward that quay is blocked by a warehouse. Report condition instead supplies boatman → keeper, ten minutes ago, ‘I saw the ferryman step onto North Quay’; no firsthand arrival memory.

**Actions C/S:** `view` → INSPECT(next-quay sightline); `boatman` → MOVE(boatman's nearby berth); `work` → WORK(landing, check the waiting rope). S specifies that buildings obscure the far quay; `view` cannot promise a location result. Conversation can attribute the report or decline certainty without selecting an action.

**Hidden/next:** Subsequent location stays hidden. In the report condition, if the keeper meets that boatman at the berth and asks when, the boatman answers ‘That was ten minutes ago; I have not seen him since.’ Only keeper receives that report. Visitor receives only keeper's actual words. It limits freshness without revealing where ferryman is now. **Producers:** identity/source memory→ID/MEMORY/REPORT/TEMP; sightline→SPACE/OBS; landing work→WORK. Retained identity is supported separately from a current body in `prepare/identity.rs`; transport whereabouts/discovery remain TRAVEL assumptions, owned by transport and SC, not memory's authority.

### S295. What did the note say?

[Source](../../../features/npc-behavior/uncertainty.md#s295-what-did-the-note-say)

**C packet:** focal Tessa Brook, thoughtful adult traveler from the study cast, uninjured; trigger: companion asks which landing her note specifies. O: Tessa sees her closed pack now. R: companion → Tessa, now, asks the landing. M: Tessa read “Use North Landing” when receiving the note this morning. I: carry the note to its recipient. **S delta:** Information refinement: Tessa recalls reading the sender's seal and exact line ‘Use North Landing, not the market steps’ this morning; she knows the note is still in her outer pack pocket. Unread condition removes all textual recollection and retains only her memory of putting the sealed note there. Same delivery obligation and literacy.

**Actions C/S:** `pack` → INSPECT(own pack contents); `walk` → MOVE(nearby road junction). S adds `note` → INSPECT(note in known outer pocket). On finding it in C, offer `note` at a later turn. The sender told Tessa she could read it to check the landing. Tessa can read the script and has the unopened note in her pack in the unread condition. Looking inside her pack and reading the note supply different observations. Refusal to disclose is speech or silence, not a special physical verb.

**Hidden/next:** Unread content stays hidden. After an authorized reading in a compatible condition, default authored reading gives Tessa ‘Use North Landing, not the market steps’; companion gets no automatic copy. Without reading, a companion's follow-up ‘May I see the note?’ is heard by Tessa only. **Producers:** pack→PROPERTY; read account→MEMORY; question→REPORT; literacy/text→DEFINITION. Physical-method-record inspection does not establish arbitrary note reading; general text comprehension/acquisition is incomplete under knowledge/SC. Tessa's cast history supplies neither this note nor its content.

### S294. Who can call off the search?

[Source](../../../features/npc-behavior/uncertainty.md#s294-who-can-call-off-the-search)

**C packet:** focal watchpost resident, responsible adult concerned for the missing traveler, uninjured; trigger: visitor reports the traveler safe. R: visitor → resident, now, “The traveler is safe.” O: resident recognizes the traveler standing beside the visitor, awake and speaking now. M: resident helped organize this morning's search. I: find the traveler and inform the searchers. **S delta:** Information refinement: resident recognizes the traveler's face and voice saying ‘I came back by the ridge’; resident sees them walking unaided. M: search captain told resident “Ring twice when the traveler comes back.” Alone condition removes all traveler observations and firsthand return speech at both levels. Keep the captain’s earlier words in S only.

**Actions C/S:** `bell` → USE(search bell, ring); `path` → MOVE(searchers' departure path); `check` → INSPECT(traveler). At either level omit `check` when the traveler is absent. S binds the bell to two rings known to this resident; no actor may inspect the report as a body.

**Hidden/next:** Visitor-alone truth remains hidden. Later report from a returning searcher to the resident: ‘I’ve been along the shore. Any news here?’ Give this only to the resident if the searcher actually returns to the post or meets them elsewhere. If the traveler-presence condition continues, resident still has only the locally observed return, not evidence every searcher knows. **Producers:** O→OBS/ID; report→REPORT; search purpose→INTENT/MEMORY; signal→CIVIC/DEFINITION. General group recall and who may end a search are future civic coordination assumptions; PS04/AG retain personal intake and decisions. Bell use cannot claim everyone returned.

### S243. A warning in time

[Source](../../../features/npc-behavior/uncertainty.md#s243-a-warning-in-time)

**C packet:** focal porter, focused practical adult, uninjured, carrying one crate; trigger: hears a nearby warning while facing away from the road. R: passerby → porter, now, “Mind the cart!” O: porter sees the warehouse door and open recess ahead; cart not visible. I: bring this crate inside. B: none supplied about the warning's truth. **S delta:** Information refinement: warning is heard from porter's left; the doorway recess is one step right, clear of goods. Porter knows the crate can be set down without blocking that recess. Cart remains unseen. This adds own geometry and sound direction, not a cart location or guaranteed evasive result.

**Actions C/S:** `look` → INSPECT(road behind porter); `side` → EVADE(clear doorway recess); `crate` → PLACE(crate,1,ground beside doorway). S supplies the same recess within one step and supported load placement; none promises avoiding an unseen cart. No selection plus a question remains possible.

**Hidden/next:** Cart/driver truth stays hidden. Default after `look`: supply porter a cart rolling past two paces to the left, with no contact; nearby passerby sees the same passage. If a prior physical choice is unresolved, record this as a fresh supplied observation, not proof that choice prevented injury. **Producers:** warning→REPORT; current view→OBS/SPACE; load→PROPERTY/BODY; work→WORK/INTENT. CTR supports warning interpretation proposals; moving carts and their perceptual timing remain TRAVEL/SPACE integration, not something this authored decision demonstrates.

### S287. A warning from the riverbank

[Source](../../../features/npc-behavior/uncertainty.md#s287-a-warning-from-the-riverbank)

**C packet:** focal traveler, moderately cautious adult, uninjured, at the ford; trigger: hears a warning before crossing. R: bank resident → traveler, now, “The ford is too deep today.” O: traveler sees flowing water but cannot judge its depth from the approach. I: reach the far-bank household. M: no previous warning history. **S delta:** Information refinement: traveler sees water covering a stone that was exposed on their last easy crossing; this is evidence of higher water, not measured depth. History condition adds two earlier warnings by this same resident followed by easy crossings; unchanged route, hunger and urgency. Each remembered crossing stays distinct from today's water.

**Actions C/S:** `bank` → INSPECT(ford from near-bank edge); `cross` → TRAVEL(far bank,ford); `ridge` → MOVE(high-bank viewpoint). S binds footing knowledge as incomplete and crossing duration/risk unknown; the viewpoint is reachable without entering water. A decision to defer crossing can be expressed without an action.

**Hidden/next:** Actual depth and warning motive stay hidden. After `bank`, default authored view shows the next stepping stone submerged and a branch moving quickly downstream; only traveler receives that observation. Resident then says ‘I have not crossed today.’ Neither update proves crossing impossible or safe. **Producers:** R→REPORT; water→OBS/SPACE; earlier experiences→MEMORY/REL; purpose→INTENT. Ford-depth assessment and seasonal traversal feasibility are incomplete TRAVEL/DEFINITION integrations; remembered false alarms do not confer hydrology or certainty.

### S103. Recognizing a tune before its player

[Source](../../../features/npc-behavior/uncertainty.md#s103-recognizing-a-tune-before-its-player)

**C packet:** focal traveler, sociable adult who enjoys music, uninjured; trigger: hears a familiar flute tune down an unfamiliar lane. O: traveler hears that melody now; player unseen. M: friend played the same tune at home and they shared a duet. I: reach the inn before supper. **S delta:** Information refinement: traveler hears the friend's distinctive extra final phrase, which they practiced together, but voice/player remains unseen. Main-street inn sign is visible; lane turn is three paces away. Same melody source and supper plan; recognition raises a possibility without establishing musician identity.

**Actions C/S:** `lane` → MOVE(lane corner); `join` → JOIN(tune, sing familiar part); `inn` → TRAVEL(inn,known main street). S binds `join` to the traveler's own voice and learned part, not the hidden musician's agreement; the trip remains an intended journey, not arrival. Ordinary speech can call out independently.

**Hidden/next:** Musician identity/history stay hidden initially. After a compatible lane approach, default authored next shows a stranger holding the flute; stranger tells traveler ‘My mother taught me this.’ Only traveler hears that account. No claim that following was executed or that the friend taught the stranger. **Producers:** sound→OBS; tune/friend→MEMORY/ID; route→TRAVEL; participation→SOCIAL. Tune recognition and learned musical performance are incomplete SOCIAL/DEFINITION/sound-owner capabilities; plain sound reception does not establish them. Coarse recognized-tune text is an explicit supplied premise.

### S112. Another voice at the shrine

[Source](../../../features/npc-behavior/uncertainty.md#s112-another-voice-at-the-shrine)

**C packet:** focal grieving visitor, reflective adult, uninjured, accompanied by a friend; trigger: another name is heard through shrine stones. O: visitor hears “Elan” from beyond the wall now; source unseen. M: remembers relative Sen's funeral here. I: spend this visit remembering with the friend. B: none supplied about gods or speaker identity. **S delta:** Information refinement: render three personally heard events in order, each from beyond the wall. The visitor hears “Elan,” then a sob, then “Elan” again. Their view is blocked and they cannot tell whether the spoken voice and the sob came from the same person. O: companion is still seated beside them. Same grief and uncertainty about who made the sounds.

**Actions C/S:** `around` → MOVE(far side of shrine); `seat` → REST(bench beside friend); `stone` → INSPECT(wall opening). S binds the walk to an accessible path and the bench's current location; inspecting stone does not identify a voice. Calling back remains optional speech.

**Hidden/next:** Living or divine source is withheld; divine condition needs separately authored world law. After `around`, default supplied sight is an unfamiliar adult sitting alone beyond wall. They tell focal ‘Elan was my brother.’ Companion remains on the first bench and receives none of that reply unless later told. **Producers:** hearing→OBS; bereavement→MEMORY/REL; purpose→INTENT; shrine law→DEFINITION. The richer sound observation needs the listener's ordered audible events. An occluded source remains unidentified. Divine communication requires authored world rules.

### S42. A star falls on the common

[Source](../../../features/npc-behavior/uncertainty.md#s42-a-star-falls-on-the-common)

**C packet:** focal sky-watcher, curious meticulous adult, uninjured, carrying a sketchbook; O: the sky-watcher saw a bright streak end beyond the sheepfold a moment ago. They could see the sky from here. Trigger/R: right afterward a shepherd on the same common calls over, “Earth flew up beyond the fold.” M: sky-watcher has drawn unusual sights on the common in this book. O: the pencil is tied to it. The shepherd is beside the watcher. **S delta:** Information refinement: shepherd identifies the fall beyond the eastern sheepfold gate, not the distant hill; sky-watcher sees fresh airborne dust there now. Same occurrence and habit of drawing; exact stone location, mass and composition remain unknown.

**Actions C/S:** `fold` → MOVE(sheepfold edge); `search` → INSPECT(ground visible from current spot); `sketch` → USE(sketchbook,draw visible ground). S binds search to the supplied visible patch and drawing to that view. After a supplied discovery only, add `lift` → TAKE(stone,1); lifting feasibility is explicitly supplied then.

**Hidden/next:** Stone/composition/other finders stay hidden. After a separately established arrival where the hollow is visible, the watcher sees a fist-sized dark stone resting in it and can reach the stone from the edge. Shepherd gets no automatic inspection. `lift` can then be offered as TAKE(stone,1); choosing it still does not transfer custody. **Producers:** streak→OBS; shepherd→REPORT; purpose→INTENT; sketch/stone→PROPERTY/DEFINITION. Meteor impacts, geological identification and search discovery are future world/knowledge capabilities; a drawing request proves neither discovery nor an accurate drawing. Custody and public access remain distinct.

### S101. A door into the drowned quarter

[Source](../../../features/npc-behavior/uncertainty.md#s101-a-door-into-the-drowned-quarter)

**C packet:** focal survivor, persistent adult with ordinary mobility, seeking recognition for their old street; trigger: miller reports finding a stair. R: miller → survivor, now, “The leak exposed a stair down.” O: survivor and miller stand beside the exposed entrance. The survivor sees its opening. M: survivor recalls their street, hearing the flood warning there and seeing two neighbors leave. M also: read the monument praising rescue of the upper city. I: have the old street named there. **S delta:** Information refinement: three dry steps are visible before darkness. Their memory places the old street below this mill. A public monument inscription recalls only the upper city's rescue, not lower-street residents. Same objective; no accessible submerged route or cause is supplied.

**Actions C/S:** `stair` → INSPECT(exposed stair entrance); `monument` → MOVE(monument forecourt,known_lane). Inspection covers the visible entrance. There is no known walkable route below it.

**Hidden/next:** Order/sluice cause stays hidden. After entrance inspection, default supplied sight shows the first landing flooded, with a dry side passage beyond reach. The survivor and miller see it. In a separate received update, the miller walks uphill on the clear lane to inspect the water inlet. Add `miller` → FOLLOW(miller) only while the survivor sees them on that route. A separate later monument-keeper report says ‘We can discuss the street's name tomorrow,’ which is no accepted inscription change. **Producers:** history→MEMORY; report→REPORT; visible stair and moving miller→OBS; entrance→SPACE/TRAVEL; inscription→CIVIC/DEFINITION. Archaeological discovery, arbitrary document reading and memorial authorization remain incomplete knowledge/civic-owner integrations; production must preserve witness scope rather than distribute omniscient town history.

### S120. A voice across the marsh

[Source](../../../features/npc-behavior/uncertainty.md#s120-a-voice-across-the-marsh)

**C packet:** focal ferryman, helpful practical adult, uninjured and able to row; trigger: hears a person call for a lift. R: from across the marsh the ferryman hears “Can anyone give me a lift?” O: their tied rowboat and the bank lookout are in view. M: Reed and Willow are the two regular stops on this ferryman’s round. I: work the marsh ferry today. **S delta:** Information refinement: caller's second cry is heard toward Willow Landing; ferryman recalls Reed is a longer winding route and Willow a short channel, without exact times. Location-known condition instead adds caller's actual ‘I am at Willow Landing’; it remains testimony.

**Actions C/S:** `height` → MOVE(bank lookout); `reed` → TRAVEL(Reed Landing,known channel); `willow` → TRAVEL(Willow Landing,known channel); `look` → INSPECT(marsh from current bank). Both packets bind the ferryman’s own rowboat and known channels. Each trip is an intended attempt, not rescue.

**Hidden/next:** Exact caller location and other rescuers stay hidden. Use a dockside follow-up only while the ferryman remains there. A different boat coming in to tie up brings an unfamiliar passenger within earshot, who calls ‘I was the one calling from the marsh; I have a lift now.’ Bank witnesses receive that sight and attributed claim, not verified identification of the original caller. The ferryman can reconsider whether to keep searching on this evidence; if the ferryman has already left, keep their actual last observation until a meeting or message can occur. A requested trip contributes no rescue result. **Producers:** call→OBS/REPORT; routes→MEMORY/TRAVEL; boat→PROPERTY; rescue purpose→INTENT. Acoustic localization, boats and passenger carrying are incomplete TRAVEL/SPACE owners. Knowing landings does not grant current knowledge of their occupants, and stopping search requires acquired evidence.

### S148. Would you vouch for Rowan?

[Source](../../../features/npc-behavior/uncertainty.md#s148-would-you-vouch-for-rowan)

**C packet:** focal Irin Vale, proud, privately loyal adult repairer from the study cast, uninjured; trigger: Dain asks publicly whether Rowan is honest. R: Dain → Irin, now, “Someone at the bread counter said a purse was missing. I say Rowan took it. Would you vouch for Rowan?” O: Rowan stands by the bread stall where Irin is shopping. M: Irin personally saw Rowan return a purse with its full contents on an earlier day. I: buy bread. B: based on their past dealings, Irin usually trusts Rowan’s word. **S delta:** Information refinement: Irin remembers counting the returned purse's twelve coins with its owner; Dain now admits ‘I saw the purse missing, not Rowan take it.’ R: Dain points to the counter and adds “Fen laid it right here.” O: Fen is at the counter and the public floor below it is visible. Same friendship and accusation; past honesty still cannot establish today's innocence.

**Actions C/S:** `rowan` → MOVE(space beside Rowan); `stall` → MOVE(bread counter). S adds `search` → INSPECT(visible floor below counter) through Dain’s stated location. A report about where Fen put the purse leaves ownership open.

**Hidden/next:** Actual culprit stays hidden. Default next: owner finds today's purse under their own cloth and tells Irin and Dain ‘Here it is; nothing is missing.’ Rowan hears if present; next-market traders do not. A later trader packet can still contain only the earlier accusation until separately updated. **Producers:** allegation→REPORT; kindness→MEMORY; friendship→REL; inspection→SPACE/PROPERTY. General reputation propagation and evidentiary judgments are incomplete SOCIAL/CIVIC capabilities; SC must keep one past good deed distinct from proof about a new event.

### S106. Where the potter gets the white clay

[Source](../../../features/npc-behavior/uncertainty.md#s106-where-the-potter-gets-the-white-clay)

**C packet:** focal potter's friend, sociable adult maker, uninjured; trigger: tile maker offers payment for directions. M: potter personally showed the pale-clay bank and asked for secrecy; focal agreed. M: both made one bowl there. O: the bowl stands on the maker’s own stall. R: tile maker points to it and offers two coins for the location where its clay was dug. M: they said they wanted clay for a large order. **S delta:** Information refinement: focal recalls reading the bank's common-use notice during the visit, the shallow seam exposed there, and potter's exact request not to sell directions. Two-coin offer remains unchanged. Public permission to dig and personal confidence are distinct; no current depletion or seller attribution is supplied.

**Actions C/S:** `potter` → MOVE(potter's nearby workshop); `bank` → TRAVEL(clay bank,remembered path); `bowl` → OFFER(focal's bowl,1,tile maker). S binds the bowl's ownership and the route learned on that trip; leading someone is not automatic consent or revelation through teleportation.

**Hidden/next:** Tile maker's independent knowledge stays hidden. Default later supplied O to potter: fresh cart tracks and a larger cut at bank, without culprit identity. Focal receives only potter's later question ‘Have you told anyone about the bank?’ Tile maker's disclosure must be a separate report, not inferred from tracks. **Producers:** promise/location→MEMORY/INTENT; payment→REPORT/ECO; bowl→PROPERTY. Finite clay depletion, general confidentiality commitments and betrayal attribution are incomplete ECO/REL/knowledge integrations; property permission alone cannot model a confidence.

### S118. The traveler who would rather stay missing

[Source](../../../features/npc-behavior/uncertainty.md#s118-the-traveler-who-would-rather-stay-missing)

**C packet:** focal boatbuilder, independent adult, uninjured; trigger: visitor brings news that their sibling is searching. O: focal sees their current workshop. R: visitor → boatbuilder, now, says sibling has heard nothing since departure. M: left the family yard to live here under their own name. I: finish fitting out this boat for the people who ordered it. O: one sheet, pen and ink lie by the written order on the bench. B: this workshop is where they want to live. They fear being pressed to return, based on earlier family requests, not knowledge of today's sibling choice. **S delta:** Information refinement: boatbuilder recalls sibling's last letter asking them to resume management of family yard. Current visitor says sibling asked only for news of safety, not an escort home. Same workshop, family relationship and wish to stay; anticipated pressure remains personal belief, not today's instruction.

**Actions C/S:** `letter` → USE(paper and pen,write letter); `yard` → WORK(current boat,fit next plank); `door` → MOVE(workshop doorway). S binds one sheet and own tools; letter delivery is separate, and no action chooses the visitor's disclosure.

**Hidden/next:** Visitor's disclosure and sibling's decisions stay hidden. Default next: visitor asks boatbuilder ‘May I tell them this town, or only that you are safe?’ Only boatbuilder receives this. If a later letter condition is used, sibling receives the exact chosen message, without an automatic visit or return. **Producers:** family past→MEMORY/REL; preference→INTENT; letter→DEFINITION/REPORT; job→WORK. Correspondence delivery and family-yard obligations are incomplete SOCIAL/TRAVEL owners, not supplied by generic name/location knowledge.

### S104. Refusing a purse to spite a rival

[Source](../../../features/npc-behavior/uncertainty.md#s104-refusing-a-purse-to-spite-a-rival)

**C packet:** focal finalist, competitive and resentful adult performer, uninjured; trigger: promoter offers a deciding match. O: tied scores displayed now. R: promoter → both finalists, offers each three coins if both return; rival says they accept to keep their stall open. M: years of rivalry. I: save for a workshop project. **S delta:** Information refinement: promoter states the rematch is at the afternoon bell and both attendance and a completed performance are needed for each three-coin fee. Rival says one fee covers tomorrow's stall rent. Same project saving and rivalry. Solo condition changes only whether each can earn without the other.

**Actions C/S:** `practice` → WORK(own performance,practice next passage); `rest` → REST(open performers’ bench at the finish); `leave` → MOVE(fair exit). Both finalists can see the bench beside the posted score. The rematch is later. Give the rival’s acceptance as their earlier words at the score board, then let the promoter ask the focal finalist for their answer. Accept/refuse terms remains independent speech and any later commitment.

**Hidden/next:** Rival's private reasoning/attendance stay hidden. Default next: promoter reports to focal ‘The other finalist is ready at the stage; I still need your answer.’ This is a report, not present sight or proof of payment. Later actual attendance/payment must be a separately supplied condition. **Producers:** offer→REPORT/ECO; rivalry→MEMORY/REL; pursuit→INTENT; match→SOCIAL/WORK. Conditional joint contracts and artistic judging remain incomplete social/economic owners; income need is attributed testimony.

### S105. The first boat home after the truce

[Source](../../../features/npc-behavior/uncertainty.md#s105-the-first-boat-home-after-the-truce)

**C packet:** focal northern guard, dutiful adult concerned for a cousin, uninjured; trigger: visitor reports a truce and asks for release. M: guard received order to hold two southern carters; cousin was reported captured south. R: visitor → guard, now, says both towns agreed release and southern keeper may act first. O: guard sees the locked room and has its key. I: guard the post. **S delta:** Information refinement: guard recalls the captain's order requires holding pending a release instruction. The captain spoke the hold order to this guard at the post. The visitor reads two names from a folded message. The guard hears the words and sees the folded paper in the visitor’s hand. Cousin's last report is two days old. Captain-confirmed condition adds captain → guard, ‘Release these two under the truce’; no cousin return is added.

**Actions C/S:** `door` → USE(cell lock,unlock); `captain` → MOVE(captain's office); `watch` → INSPECT(road approach). Both packets supply the guard's own key and physical access. Possessing the key makes unlocking physically available; it grants no authority to disregard the hold order. Only the captain-confirmed condition supplies an authoritative release instruction.

**Hidden/next:** Southern release and cousin whereabouts stay hidden. Default next: captain's named messenger tells guard ‘The captain confirms release; I have no news of your cousin.’ Guard/deputy hear it; families outside do not automatically learn. Door opening and the carters' own departure remain separate supplied outcomes. **Producers:** old/new orders→MEMORY/REPORT/CIVIC; cousin→REL; lock→PROPERTY/SPACE. Truce authority, detention and inter-town news are future CIVIC/TRAVEL integrations; receipt of a report cannot silently cancel an authoritative order or compel continued confinement.

### S114. Surrender with a companion still unaccounted for

[Source](../../../features/npc-behavior/uncertainty.md#s114-surrender-with-a-companion-still-unaccounted-for)

**C packet:** focal resident, protective adult, uninjured and holding a staff; trigger: opponent drops theirs and asks to stop. O: focal sees dropped staff and open hands now; the second person is out of sight. R: the person facing the resident says “I want to stop.” M: second person threatened the group moments ago and was last seen turning the corner. I: get companions clear. **S delta:** Information refinement: the dropped staff lies two paces from their open hands; the missing fighter was last seen behind the right-hand wall five seconds ago. One companion is standing beside focal, watching that corner. Same threats and protective purpose; neither dropped staff nor silence proves group surrender.

**Actions C/S:** `back` → EVADE(clear space behind focal); `guard` → DEFEND(visible opponent,staff guard); `corner` → INSPECT(corner sightline); `hit` → STRIKE(visible opponent,staff). S binds only currently visible opponent for directed physical choices; corner inspection has unknown result. Not attacking is available through no action, without accepting terms automatically.

**Hidden/next:** Missing fighter's intentions stay hidden. Default next supplies their visible return at corner, staff on ground and hands raised, plus ‘I stop too’ to those present. This permits a new choice; it neither proves earlier peace nor orders focal or companions to accept it. **Producers:** surrender→REPORT/OBS; missing threat→MEMORY; protection→INTENT; methods→BODY/DEFINITION. CTR owns actual contact/defense readiness; group ceasefire recognition and later trust remain incomplete SOCIAL/REL contracts. An attempted guard is not proof of protection.

### S115. A former enemy at the refuge door

[Source](../../../features/npc-behavior/uncertainty.md#s115-a-former-enemy-at-the-refuge-door)

**C packet:** focal refuge keeper, protective but resentful adult, uninjured; trigger: recognizes caller at dusk. O: keeper sees caller outside and an approaching crowd, not its private plans. M: sibling reported this caller refused them shelter during the feud. R: caller → keeper, asks for shelter from people seeking revenge. I: keep refuge occupants safe. M: training grants keeper discretion over this door. **S delta:** Information refinement: keeper sees three approaching people, one carrying a club, and hears ‘Bring the caller out.’ Caller is alone at the door; keeper recalls sibling's exact earlier shelter-refusal account. Same discretion and grievance. Visible club/threat add present evidence without supplying crowd's private plan.

**Actions C/S:** `open` → USE(refuge door,open); `bar` → USE(refuge door,bar); `yard` → MOVE(inside courtyard). S binds key/bar within reach and the same occupied refuge; opening permits an attempt to enter, not forced admission or safety.

**Hidden/next:** Caller remorse and future crowd choice stay hidden. Default next: crowd turns back after a distant bell and keeper sees them leave the lane; caller says ‘May I go home now?’ Only current doorway witnesses receive this. Opening the refuge earlier is not proof it caused dispersal. **Producers:** recognition→ID/OBS; grievance→MEMORY/REL; plea→REPORT; door discretion→CIVIC/PROPERTY. Refuge policy and crowd coordination are future social/civic-owner integrations; distinguish physical door control, invitation and lawful admission.
