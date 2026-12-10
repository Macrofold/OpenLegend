# Bodies, travel, care and the changing environment: authored decision packets

[Study contract](README.md) · [Action templates](actions.md) · [Production input audit](producers.md)

These are frozen fictional premises for the decision-only study, not current runtime output or new world rules. C is the coarse packet; S adds only its stated detail to the same opening. Named comparison conditions intentionally vary the stated fact separately from C/S. Read the shared defaults for omitted O/R/M/B/I fields, independent optional speech, no new action, continuing or stopping existing work, unknown duration/effort, participant authority and independently authored next circumstances. Action IDs are local to the case and expand through the shared templates; no choice is executed. Every producer mapping below is a future production audit, not a dependency of running these supplied packets.

Unless a case overrides them, the focal person is an adult with ordinary sight, hearing, speech and walking ability, free hands and no immediate bodily distress; ID/BODY owns these authored defaults. Specific pain, fatigue, sleep, injury, age and held items override only the matching defaults. Every offered local MOVE has a personally known open walking route, and each REST place is available to the focal person. These premises grant no hidden identity, permission, work method, transport or effect. A named cast member has only the personal facts explicitly stated here. Later replies quoted below are authored defaults; use actual generated words when that separate participant was run, and never count a default as their independent choice.

### S232. Using someone else's hearth

[Casebook source](../../../features/npc-behavior/livelihood.md#s232-using-someone-elses-hearth)

**C packet.** Focal hearth keeper; trigger: a visitor begins cooking. O(now, visible hearth two paces away): visitor puts their fish over the flame; keeper's pot occupies the left hook, right hook is empty. M(keeper's own preparation this morning): keeper brought and owns the remaining three logs; visitor has not asked to use them. I: cook the keeper's stew. B: the visitor's intended cooking time is unknown.

**S delta.** O identifies the visitor's fish on a separate skewer; left edge is clear. M: keeper previously rested this pot on that edge while using both hooks. This supplies spatial detail, not permission or predicted fuel use.

**Actions C/S.** Both: `left→PLACE(own_pot,1,left_edge)`; `wood→PLACE(own_log,1,fire)`; `check→INSPECT(visitor_fish)`. The keeper can speak without selecting one; objection does not move the visitor's fish.

**Hidden.** Visitor's ownership of fuel, hunger and willingness to move are unsupplied.

**Next authored circumstances.** R(visitor→keeper): “I brought one log for this.” Later O: visitor places one log beside hearth; ownership remains their report.

**Producers.** OBS→fish/pot positions; PROPERTY→keeper's logs/pot; WORK/DEFINITION→cooking context; MEMORY→earlier placement. Coarse visible placement has native owners; two-pot clearance and fuel-use estimates need installed hearth definitions. No automatic inference of rightful access or sufficient heat.

### S277. A shared hearth or someone’s supper

[Casebook source](../../../features/npc-behavior/livelihood.md#s277-a-shared-hearth-or-someones-supper)

**C packet.** Focal hearth keeper; trigger: visitor arrives with their own pot. O(now): one cooking place beside the keeper's pot is open; visitor sets their pot there. M(condition reserved): this morning keeper told household Mara, “I'll keep that place for your supper.” In the unreserved condition that exchange never occurred; all other facts match. I: finish keeper's own soup.

**S delta.** O: a third flat support is beside the hearth, reachable by shifting keeper's pot one handspan; M: keeper previously balanced that pot there. No guarantee that all three meals finish together is supplied.

**Actions C.** `edge→PLACE(own_pot,1,left_edge)`; `stir→WORK(own_soup,stir_current_pot)`; `look→INSPECT(visitor_pot)`. **S:** same plus `third→PLACE(own_pot,1,third_support)`. Reserved place is a social undertaking, not an invisible physical lock.

**Hidden.** Mara's arrival time and visitor's response to a request remain unknown.

**Next authored circumstances.** O: Mara arrives carrying one pot. R(Mara→keeper): “Is the place you promised still free?” Only the reserved condition contains that promise; in the unreserved condition Mara asks, “Is there room for my pot?” Each participant receives only their specified speech/observations.

**Producers.** OBS/SPACE→occupied supports; REPORT/MEMORY/INTENT→exact promise and its recipient; WORK→current soup. Remembering the reservation can use retained speech; collision-safe third-support offers require hearth geometry beyond a prose reservation.

### S235. Finishing a small job for someone

[Casebook source](../../../features/npc-behavior/livelihood.md#s235-finishing-a-small-job-for-someone)

**C packet.** Focal cook; trigger: helper places wood on the campfire. O(now, unobstructed): added wood is burning and flame reaches the pot support. M(own request five minutes ago): cook asked helper to feed the fire. I: cook one owned fish; fish and one owned spare log are beside the cook, with the cook's pan on the support. B: cooking time is unknown.

**S delta.** O supplies the same flame as successive observed readings over thirty seconds, with no extinguishing; cook recalls this support and this fish size from yesterday's cooking. Do not convert that comparison into “supper is ready.”

**Actions C/S.** `cook→PLACE(own_fish,1,own_pan_over_fire)`; `spare→PLACE(own_log,1,fire)`; `check→INSPECT(fire)`. Speech thanking the helper is independent; placing fish begins an attempt.

**Hidden.** Fish's eventual doneness and whether the fire will persist are absent.

**Next authored circumstances.** Failure continuation O: fire is out and fish remains visibly raw. Alternative success O: flame continues and fish has the familiar opaque flesh of yesterday's cooked meal; actual doneness remains uncertain. Helper learns only if present or told.

**Producers.** OBS/TEMP→flame and sustained heat; PROPERTY→fish/log; WORK→cooking method; REPORT/MEMORY→request. Native process/result owners can supply supported cooking results; visual flame-to-heat adequacy and sensory doneness need an authored definition, not automatic success from the helper's request.

### S236. Interfering with a worker's supply

[Casebook source](../../../features/npc-behavior/livelihood.md#s236-interfering-with-a-workers-supply)

**C packet.** Focal craftsperson; trigger: visitor picks up the loose cord. O(now): visitor lifts the cord from beside the workbench and still holds it. I: bind the handle of an owned basket; M: craftsperson selected that cord for the job. Condition single: no other cord is in the craftsperson's own supplies; condition spare: one identical length is visible in their open box.

**S delta.** O gives the piece as one arm-length; the unfinished handle needs one arm-length by the craftsperson's known method. In spare condition, the open box piece has that length too. No hidden inventory is revealed.

**Actions C/S.** `inspect→INSPECT(basket_handle)`; `aside→PLACE(own_basket,1,bench_side)`; in spare condition `bind→WORK(basket_handle,bind_with_box_cord)`. Asking for the held cord is optional speech, not unilateral transfer.

**Hidden.** Visitor's reason, future return and private possessions are unknown.

**Next authored circumstances.** R(visitor→worker): “I need it to tie one parcel.” Later O: visitor sets the same cord back on the bench, or the bench remains empty; do not infer completed parcel work.

**Producers.** OBS→witnessed pickup and current custody; PROPERTY/WORK/DEFINITION→exact usable cord and binding requirements; INTENT→basket purpose. Native custody is distinct from ownership. Fine length and method eligibility need source definitions; stock removal alone cannot identify a thief.

### S238. A technique passed on

[Casebook source](../../../features/npc-behavior/livelihood.md#s238-a-technique-passed-on)

**C packet.** Focal learner; trigger: instructor explains a cord-making technique directly. R(now, instructor→learner): “Twist each of these two fiber strands, then wind them together the other way.” O: instructor holds two twisted strands and a finished short cord. M: learner has not tried this method. I: finish sorting their own fiber today; owns two loose strands on the bench.

**S delta.** O adds an uninterrupted demonstration of each strand's twisting direction and the joined cord holding a small hanging weight. This establishes one demonstration, not the learner's competence or all loads.

**Actions C/S.** `try→MAKE(cord,1_short_length,demonstrated_two_strand_method)` using the two owned strands; `look→INSPECT(demonstration_cord)`; `sort→WORK(own_fiber,sort_next_handful)`. Instructor controls whether they continue teaching.

**Hidden.** Whether the learner's first attempt holds; instructor's unspoken assessment.

**Next authored circumstances.** Supply a learner-visible trial that unravels, or a short cord that holds the same weight; subsequent use is a new decision.

**Producers.** REPORT/OBS→explanation/demonstration; MEMORY→personally retained method; WORK/PROPERTY→materials; DEFINITION→strand operations. Existing action-experience learning can retain supported methods; arbitrary demonstrated technique extraction and motor skill are not established by quoted instructions. No cord appears from “learning.”

### S279. The work a helper wants to do

[Casebook source](../../../features/npc-behavior/livelihood.md#s279-the-work-a-helper-wants-to-do)

**C packet.** Focal woodcutter; trigger: neighbor offers help. R(now, neighbor→woodcutter): “I can split some of this wood.” O: woodcutter's own axe rests beside them, an uncut pile and a cut stack are visible. I: finish the contracted pile. M(contract, heard yesterday): either a fixed day wage, or payment for each load personally split; only this term varies.

**S delta.** R(original contract) specifies two coins for the day versus one coin per personally split load. O: cut stack is half a load; no second axe is present. Neither offer gives the neighbor possession of the axe.

**Actions C/S.** `split→WORK(contract_pile,split_next_log_with_own_axe)`; `stack→WORK(contract_pile,stack_next_cut_log)`; `axe→OFFER(own_axe,1,neighbor)`. Agreement about roles is optional speech; the neighbor can decline.

**Hidden.** Neighbor's skill and employer's future response to shared work.

**Next authored circumstances.** Default authored R(neighbor→woodcutter): “I'll stack the cut wood while you split.” Alternative R: “I'd rather split; may I use your axe?” If the neighbor instead runs independently, deliver their actual chosen words. Neither reply starts work or transfers the axe.

**Producers.** REPORT/MEMORY→pay terms; PROPERTY/WORK→axe, piles, active task; ECO→wage basis. Exact wage contracts and credit for personal labor are missing production inputs requiring authored employment ownership; no payment calculation is designed here.

### S280. A hand with the boat

[Casebook source](../../../features/npc-behavior/livelihood.md#s280-a-hand-with-the-boat)

**C packet.** Focal boat owner; trigger: familiar neighbor offers repair help. O(now): one plank seam leaks while the boat sits shallow in water; owned caulking tools and fiber are on the bank. R(neighbor→owner): “I can help with the seam.” M(proven condition): owner watched neighbor's earlier repair remain sealed during a trip. Unknown-work condition retains equal acquaintance but no repair episode. I: repair this seam.

**S delta.** O identifies the leaking seam, dry neighboring plank and one loose old packing strand; M in proven condition identifies that prior repair as caulking another plank seam, not universal boat expertise.

**Actions C/S.** `inspect→INSPECT(leaking_seam)`; `bank→MOVE(own_tools_on_bank)`. The owner can offer use of the tools in speech. Add `tools→OFFER(caulking_tools,1_set,neighbor)` only once the set and recipient are both in reach. The neighbor decides whether to take it or work.

**Hidden.** Neighbor's actual skill and concealed damage beneath the plank.

**Next authored circumstances.** R(neighbor→owner): “May I try this short seam?” A later authored trial shows water still seeping there; an alternative shows no seepage during a one-minute check, not lifetime reliability.

**Producers.** OBS/WORK/PROPERTY→seam/tools; MEMORY/REL→specific witnessed repair and acquaintance. Native episode retention can carry testimony or a witnessed result; boat leakage, repair affordances and durability need watercraft definitions. Preserve which was personally observed.

### S281. Minding a stall

[Casebook source](../../../features/npc-behavior/livelihood.md#s281-minding-a-stall)

**C packet.** Focal neighboring vendor; trigger: stallholder asks for temporary cover. R(now, stallholder→vendor): “Mind my stall while I fetch water?” O: both stalls are three paces apart with clear sight between; focal vendor's stock remains at their stall. Customer condition: a customer stands there asking to buy one loaf. Empty condition: no customer is present. I: sell own bread.

**S delta.** R: stallholder says the trip usually takes five minutes and asks only that goods remain on the table; no price-setting or authority to sell is granted. This is the stallholder's estimate.

**Actions C/S.** `neighbor→MOVE(neighbor_stall_front)`; `watch→INSPECT(neighbor_stock_from_own_stall)`; customer condition `bread→OFFER(own_loaf,1,own_customer)`. Staying at one's own stall needs no compulsory action. A verbal agreement does not sell anyone's goods.

**Hidden.** Actual absence duration and shoppers who may arrive later.

**Next authored circumstances.** O: a visitor stands at neighboring stall. R(visitor→focal vendor): “Who can sell me that pot?” Its price and authority to sell remain absent.

**Producers.** OBS/SPACE→sight and distances; REPORT→delegation scope/estimate; PROPERTY/ECO→separate stock and customers; INTENT→own trade. Watching is not loss prevention. Delegated stall-selling permissions remain a future commerce contract.

### S282. Calling a helper back

[Casebook source](../../../features/npc-behavior/livelihood.md#s282-calling-a-helper-back)

**C packet.** Focal helper; trigger: requester withdraws a carrying request. R(now, requester→helper): “You don't need to carry the sack; I have it covered.” M(five minutes earlier): helper agreed to carry this sack to the storehouse. I: that carrying intention, not yet started. M: last saw the sack at the yard gate five minutes ago; own workbench is twenty paces behind. Visible-carrier condition O: another person holds the named sack; unseen condition gives no sack location.

**S delta.** Visible condition adds a continuous view of the person lifting that sack and walking toward the storehouse entrance. The helper sees neither arrival nor unloading. Unseen condition retains only the report, with requester currently beside helper.

**Actions C/S.** `ownwork→MOVE(own_workbench)`; `check→MOVE(last_seen_sack_location)`; visible condition `follow→FOLLOW(other_carrier)`. A revision of helper's own intention is separate from physical movement and does not revoke another person's work.

**Hidden.** Sack's eventual delivery and other carrier's private commitment.

**Next authored circumstances.** R(requester→helper): “The sack is on the storehouse bench now.” Alternative O: helper personally sees that identified sack there. These remain distinct evidence conditions.

**Producers.** REPORT/MEMORY/INTENT→request, withdrawal and personal aim; OBS/SPACE→pickup sequence; PROPERTY→identified sack. Existing goals and activity results cannot turn another person's pickup into completed delivery. Sequence recognition requires continuity; a heard withdrawal can justify reconsideration without direct corroboration.

### S249. Calling a sleeper by name

[Casebook source](../../../features/npc-behavior/livelihood.md#s249-calling-a-sleeper-by-name)

**C packet.** Focal companion Rowan; trigger is an authored wakeful decision point, not a wake detector. BODY: companion is now awake and drowsy beside the camp hearth. R(now, known traveling companion→focal): “Time to set out, Rowan.” M: focal agreed yesterday to travel with them this morning. O: blanket, boots and companion are nearby. The separate slept-through condition contains no decision call or heard quotation.

**S delta.** BODY supplies stiffness in legs and no reported pain; O shows daylight through the shelter opening; M retains the same agreement without an exact departure deadline.

**Actions C/S.** `sit→USE(own_sleeping_place,sit_up)`; `boots→USE(own_boots,put_on)`; `rest→REST(own_sleeping_place)`. Answering, asking for time or saying nothing is independent speech.

**Hidden.** Whether the caller would wait and the cause of drowsiness.

**Next authored circumstances.** Default later R(caller→awake Rowan): “I'll wait by the well; come when you're ready.” If caller ran separately, preserve their actual reply instead. The slept-through condition supplies no heard words until an explicit wakeful update; silence never agrees to departure.

**Producers.** BODY/TIME→wake state; REPORT→personally heard name/call; MEMORY/INTENT→agreement. Sound-induced waking and sleep-stage thresholds need body/hearing integration evidence. The supplied awake packet tests post-wake choice only; never label it successful perception.

### S242. Calling for a hand

[Casebook source](../../../features/npc-behavior/livelihood.md#s242-calling-for-a-hand)

**C packet.** Focal passerby; trigger: hears a plea. R(now, unidentified voice→nearby listeners): “I've fallen! Could you give me a hand?” O: path bends beside a wall; speaker is not visible. Focal is walking to market, can walk, and knows the bend opens onto a verge ten paces ahead. B: the voice's exact location and injury are unknown.

**S delta.** O supplies a perceived direction beyond the wall and a second spoken “By the low gate,” which focal recognizes from earlier walks; it does not reveal the speaker's body or state.

**Actions C.** `bend→MOVE(path_bend)`; `market→TRAVEL(market,known_path)`; `listen→INSPECT(heard_voice_direction)`. **S:** add `gate→MOVE(low_gate_approach)`. Calling back is optional speech to the heard voice, not a diagnosis or rescue.

**Hidden.** Speaker's exact injury, identity and whether someone else is already helping.

**Next authored circumstances.** Default later O(passerby): an adult sits beside the low gate, holding their ankle; no cause or diagnosis is supplied. Alternative R(visible neighbor→passerby): “I helped them up; they are sitting by the gate.” These are separately supplied view/testimony conditions, never inferred from movement.

**Producers.** REPORT/OBS→heard words and bounded localization; SPACE/TRAVEL→known route; BODY→mobility. Hearing exists; fine occluded localization and hidden-person search remain qualified separately. TEND requires a later reachable person and explicit offered care.

### S266. A hand getting up

[Casebook source](../../../features/npc-behavior/livelihood.md#s266-a-hand-getting-up)

**C packet.** Focal seated person; trigger: companion offers a hand. R(now, companion→focal): “Would you like a hand up?” O: companion stands beside the low step, hand extended; focal's own stick rests within reach. BODY(condition sore): knee hurts when bearing weight; condition ordinary: no knee pain is supplied. I: get up to leave.

**S delta.** BODY in sore condition distinguishes tolerable sitting from pain on the last attempted rise; M: focal used this stick to stand yesterday. O gives the companion's hand reachable without leaning off the step. No lifting strength or guaranteed balance is claimed.

**Actions C/S.** `hand→TEND(self,attempt_rise_using_offered_hand)`; `stick→USE(own_stick,support_attempted_rise)`; `sit→REST(low_step)`. The companion's offered hand supplies current invitation, not control of their later movement.

**Hidden.** Whether the knee bears weight and whether the helper can support the full load.

**Next authored circumstances.** Default supported-rise intervention: focal is upright, feels unsteady, and still has the offered hand in their right hand; helper sees them standing and feels their grip. Alternative failed-rise intervention leaves focal seated with the same sore/ordinary knee condition. Words of acceptance alone establish neither outcome.

**Producers.** BODY→pain/proprioception; REPORT/OBS→offer and reach; CARE/SPACE→supported-rise affordance. Coordinated lifting, assistance strength and rehabilitation are future care/body inputs, not general cognition capabilities.

### S299. Arriving hurt and saying nothing

[Casebook source](../../../features/npc-behavior/livelihood.md#s299-arriving-hurt-and-saying-nothing)

**C packet.** Focal market cook; trigger: injured visitor comes into view without speaking. O(now, three paces, daylight): visitor's forearm has a fresh-looking open cut with blood at its edge; they hold that arm close. Cook owns the soup, pot, ladle and empty stool beside the stall; holds the ladle over the pot. I: serve the waiting customer. B: injury cause and severity are unknown.

**S delta.** O adds continued dripping over ten seconds and an unsteady step, without claiming blood loss volume, diagnosis or hidden attacker. R from visitor remains absent.

**Actions C/S.** `ladle→PLACE(own_ladle,1,pot_rest)`; `approach→MOVE(visitor_side)`; `serve→OFFER(own_soup,1_bowl,waiting_customer)`. The cook can invite the visitor to use the stool where it is. Offer moving the stool to the visitor only at a later decision when the cook can reach the stool and the placement spot and has a free hand. The visitor chooses whether to sit. Examination or touch needs a separate care choice and the visitor’s response.

**Hidden.** How injury occurred, pain, willingness to receive care and prognosis.

**Next authored circumstances.** Authored R(visitor→cook): “I'd like to sit. Please don't touch my arm.” O keeps visitor standing until a separately declared seating; no care or recovery occurs automatically.

**Producers.** OBS/BODY→visible wound signs; PROPERTY/WORK→ladle/soup; CARE→care options. Current body damage need not render these exact sensory signs; richer injury presentation and aid permissions remain named body/care integration gaps. Observation does not assign medical knowledge.

### S54. Care when the recipient wants an ordinary visit

[Casebook source](../../../features/npc-behavior/livelihood.md#s54-care-when-the-recipient-wants-an-ordinary-visit)

**C packet.** Focal recovering friend at home; trigger: familiar visitor sits opposite the unfinished board. O(now): board is on the table. The focal person's piece is at near-left, the visitor's at far-right, and center and near-right are empty; focal knows this piece may move to either neighboring square. Visitor is within conversation distance; own water cup is beside focal. M(last visit): it is focal's turn; both agreed to resume. BODY: sitting is comfortable; exertion tires focal. I: finish this game; disposition includes enjoying competition.

**S delta.** M: visitor moved their piece from center to far-right last visit; focal had moved theirs from near-right to near-left. O: covered supper bowl is within reach.

**Actions C.** `centre→USE(board,move_own_piece_to_centre)`; `right→USE(board,move_own_piece_to_near_right)`; `rest→REST(own_chair)`; `water→CONSUME(own_water,1_cup)`. **S:** same. A move request leaves the current turn in place until a later supplied board change. Visitor's intended chores are private unless spoken.

**Hidden.** Visitor's preferred activity and whether the considered move wins.

**Next authored circumstances.** Deliver the visitor's actual generated reply separately. Later authored BODY: focal feels tired after sitting. If a score is used next visit, bind the actual declared game result; no win or gratitude is assumed.

**Producers.** MEMORY/REL→shared game/history; BODY→fatigue; SOCIAL/DEFINITION→board position and legal move; PROPERTY→water. A board game and illness-recovery curve lack a selected production owner; keep board rules authored and decision-only. No automatic relationship improvement.

### S160. The open table and the last berries

[Casebook source](../../../features/npc-behavior/livelihood.md#s160-the-open-table-and-the-last-berries)

**C packet.** Focal Sella Vale, seventy-two, sociable and kindly, proud of her independence. Trigger: hungry visitor asks for food. R(now, visitor→Sella): “I'm hungry. Have you something to eat?” O: visitor stands at Sella's table. PROPERTY known from Sella's count: two berries in her bowl. M(this morning, own speech to Maren): “I'll keep two berries for you.” I: keep that promise. M: personally knows a berry patch by the lane from earlier visits. A separate plentiful condition changes stock to eight berries only.

**S delta.** M: Sella picked berries yesterday at a patch she can reach by the lane; travel usually took ten minutes each way then. B: today's ripe yield is unknown. No hunger diagnosis beyond the visitor's stated need.

**Actions C.** `one→OFFER(own_berries,1,visitor)`; `give→OFFER(own_berries,2,visitor)`; `patch→TRAVEL(known_patch,lane)` requests departure now; `sit→REST(own_table_seat)`. **S:** same menu. Sella can depart on her own or discuss a possible trip and wait for the visitor's answer. Gathering can be a future private intention, not a reachable pickup from the table. Maren's berries remain an obligation, not a second invisible stock.

**Hidden.** Patch yield, visitor's willingness to wait, Maren's arrival.

**Next authored circumstances.** If a handover is declared, each participant sees the received quantity. Subtract only that quantity from Sella's two or eight berries. Later R(Maren→Sella): “Have you kept my two berries?” Without that intervention retain original stock.

**Producers.** PROPERTY→owned count; REPORT/MEMORY/INTENT→promise/request; SPACE/TRAVEL→known patch; ECO→food alternatives. Native transfer/gathering owners exist for supported items; full recipient-aware promise influence and prior travel estimate remain evidence questions.

### S189. Ada, a hare and the person waiting

[Casebook source](../../../features/npc-behavior/livelihood.md#s189-ada-a-hare-and-the-person-waiting)

**C packet.** Focal Ada, adult who enjoys watching hares and has practiced sling hunting; trigger: sees a hare while heading to an appointment. O(now): hare is eight paces ahead on the verge, within Ada's practiced sling range with a clear shot; route to friend's home continues past it. M(yesterday, friend→Ada): meet at their home before the midday bell; Ada agreed. I: attend. BODY/PROPERTY condition fed: Ada carries one meal; scarce condition: empty pack, felt hunger after days of little food. Ada knows a hunting method and carries its sling and two stones.

**S delta.** M: last walk from here took ten minutes; the bellkeeper told Ada ‘The three-stroke warning rings fifteen minutes before midday.’ O: Ada just heard those three strokes. B: she estimates about fifteen minutes remain if that schedule holds. O also shows the hare moving toward bushes; escape is unknown. In the accompanied condition Ada walks beside Lin. The person whose home she agreed to visit is Bea. Bind both identities to the relevant observation or remembered speech. The companion’s food becomes known only if offered.

**Actions C/S.** `meet→TRAVEL(friend_home,known_lane)`; `watch→INSPECT(hare)`; `hunt→STRIKE(hare,sling_with_one_stone)`; fed condition `eat→CONSUME(own_meal,1)`. Hunting is an attempt with uncertain duration/yield, not a guaranteed meal.

**Hidden.** Friend's patience, hare's future motion and unreported alternative food.

**Next authored circumstances.** Hunt continuation, only after a declared trial: Ada sees the hare disappear into bushes and hears the midday bell; no meat is supplied. Friend's separate packet has the bell and Ada absent, without a hunt explanation. In the accompanied condition, during the shared walk, before anyone leaves the verge or a hunting trial occurs, Ada hears the companion say ‘Here, you can have my meal’ and sees them hold it out. Add `meal→ACCEPT(companion's_one_cooked_meal_as_free_gift)` to that turn, without receipt or eating. A later supplied encounter gives Ada a neighbor's report: ‘Your friend told me, “I cannot wait longer,” then I saw them leave for the workshop.’ That is testimony about departure, not knowledge of the friend's private feelings; the next meeting preserves Ada's actual earlier explanation.

**Producers.** BODY→felt deprivation; TIME/REPORT/MEMORY/INTENT→appointment; CREATURE/OBS→hare; WORK/PROPERTY→hunting equipment. Native hunger, goals and attack owners cover parts; prolonged-deprivation meaning, acquired ETA and appointment/hunt tradeoff need qualification, not urgency forced by the study.

### S60. Returning to a walk after a long absence

[Casebook source](../../../features/npc-behavior/livelihood.md#s60-returning-to-a-walk-after-a-long-absence)

**C packet.** Focal friend with reduced mobility; trigger: familiar walking companion visits on a day focal wants to go outside. BODY: short walking causes fatigue, no current pain at rest. M: focal completed the short lane alone yesterday; remembers the old hill route from before becoming less mobile. I: would like to see the first hill viewpoint today, without a promise to reach the summit. O: both people stand in the doorway, with the focal person's own stick and packed lunch basket at hand.

**S delta.** M: gentler path reaches that viewpoint without the steep steps; focal used it previously. R(now, companion→focal): “I can carry lunch, or meet you there.” This states their offer, not a chosen arrangement.

**Actions C.** `lane→TRAVEL(lane_end,level_lane)`; `hill→TRAVEL(first_viewpoint,old_hill_path)`; `home→REST(home_table)`. **S:** add `gentle→TRAVEL(first_viewpoint,gentler_path)`; `lunch→OFFER(own_lunch_basket,1,companion)` for carrying. Present each route as its own departure and the handover as its own offer. A request for help or a basket offer can end this turn. Check custody and position before any later departure.

**Hidden.** Today's stamina at the hill and companion's private preference.

**Next authored circumstances.** Later authored O/BODY: focal is at first viewpoint, breathing harder and tired, lunch still packed. This location is an intervention, not travel success; returning or eating there remains a new choice.

**Producers.** BODY/MEMORY→capacity/history; SPACE/TRAVEL→personally known routes; REPORT→help terms; CARE→mobility assistance. Route grading, variable mobility and carried-load effect need authored body/travel data; no recovery or summit arrival is inferred.

### S45. Two strips of barley

[Casebook source](../../../features/npc-behavior/livelihood.md#s45-two-strips-of-barley)

**C packet.** Focal grower; trigger: planting day with two empty strips. O: each strip is cleared and within owned/shared agreed planting ground. PROPERTY: one bag upland seed and one familiar-barley bag, each sufficient for one strip by focal's farming knowledge. R(sister→grower, now): she wants familiar barley for household bread. M: grower brought upland seed from a grower who called it early-ripening. B: its yield here is unknown.

**S delta.** R(original supplier): their crop ripened before autumn rain on upland soil; no claim about this soil. M: sister prefers bread from familiar grain after last year's baking. Same quantities and ground.

**Actions C/S.** `upland_left→WORK(left_strip,sow_one_bag_upland_seed)`; `upland_right→WORK(right_strip,sow_one_bag_upland_seed)`; `familiar_left→WORK(left_strip,sow_one_bag_familiar_seed)`; `familiar_right→WORK(right_strip,sow_one_bag_familiar_seed)`; `left→INSPECT(left_strip)`; `right→INSPECT(right_strip)`. Each bag covers one strip and each strip takes one bag. The grower can request one planting now and choose separately what to do with the other strip. The sister chooses her own work.

**Hidden.** Weather, yield and household's future taste judgment.

**Next authored circumstances.** Fresh harvest condition declares upland barley was sown in the left strip and familiar barley in the right; grower sees left stalks yellow and firm-grained, right stalks still green, and recalls their own method identifying those signs. Alternative both-ripe condition gives those ripe signs to both strips. A separate later harvest intervention supplies one counted unmilled bag from each in grower's own store, with permission to use both for household food or seed. Milling a bag is another intervention and leaves none of that bag available for sowing.

**Producers.** PROPERTY/SPACE/WORK→strips/seed; REPORT/MEMORY→supplier/taste evidence; ECO/DEFINITION→ripening and weather. Seasonal crops, seed lineage and regional yield are absent production inputs; case tests choices under supplied agronomy only.

### S48. Summer above the tree line

[Casebook source](../../../features/npc-behavior/livelihood.md#s48-summer-above-the-tree-line)

**C packet.** Focal cheesemaker's adult daughter; trigger: summer departure is being discussed. M: has helped at upland pasture every summer; knows the town market and pasture route. I: would like to sell cheese from her own stall this year. R(parent→daughter, now): “I'm taking the herd uphill this week.” O: packed cheese baskets at home; daughter has two own coins, but owns neither herd nor an established stall lease.

**S delta.** R(market keeper→daughter, earlier today): one stall by the market's east gate may be hired for two coins per day; daughter has two own coins. R(parent): they are willing to discuss sending cheese down; no quantity or delivery promise yet.

**Actions C.** `parent→MOVE(parent_at_packing_table)`; `market→TRAVEL(market,known_town_lane)`; `pasture→TRAVEL(pasture,known_upland_path)` as a departure intention. **S:** add `stall→TRAVEL(offered_east_gate_market_stall,known_market_lane)`; no immediate sale of parent's cheese.

**Hidden.** Parent's assent, future cheeses, demand and daughter's later homesickness.

**Next authored circumstances.** Authored R(parent→daughter): “You may sell one basket of six cheeses; keep one coin per cheese and bring the rest home.” No selling price or delivery is guaranteed; cheese reaching town needs a separately declared arrival.

**Producers.** ID/INTENT/MEMORY→ambition/experience; REPORT/ECO→stall terms; CREATURE/TRAVEL/WORK→herd and cheesemaking. Seasonal migration, cold-chain/yield and delegated sales need gameplay owners; this packet claims only understood opportunities.

### S192. A flock at the edge of rising water

[Casebook source](../../../features/npc-behavior/livelihood.md#s192-a-flock-at-the-edge-of-rising-water)

**C packet.** Focal shepherd; trigger: the visitor stops on the market road beside the rise and speaks to the shepherd. O(now): water covers grass near the shepherd's twelve sheep, which remain on a dry rise. M: shepherd walked the ridge route last week and reached high ground; grower directly refused passage through standing oats yesterday. I: bring the flock to high ground and sell wool at today's market. M: ridge journey with flock usually takes two hours. R(market keeper→shepherd, this morning): market closes one hour after the midday bell. O: shepherd just heard that bell; closed but unlatched gate through oats is within reach, grower visible at field edge, ridge path starts beside rise. PROPERTY: shepherd's packed wool sack is beside them. The visitor is within reach. R(now, known visitor→shepherd): “I can take your wool to market and bring the payment back.”

**S delta.** O gives two waterline readings ten minutes apart, both below the rise; no forecast of drowning. M: oats shortcut previously took half an hour; sheep can trample standing stems, learned from an earlier witnessed flock passage. R(visitor): they ask no fee and intend to report before evening. The earlier market notice and the visitor's quoted terms retain their original speakers.

**Actions C/S.** `ridge→TRAVEL(high_ground,known_ridge_path)` (“Start up the ridge path”); `gate→USE(oat_gate,open)`; `wool→OFFER(own_wool_sack,1,visitor)` (“Offer the visitor my wool sack to take to market”); `grower→MOVE(grower_at_field_edge)`. Only S knows where the oat route leads. With the gate closed at either level, approach or open it first. At an open gate a later S packet may offer the known oat route. Selecting a departure requests the shepherd's first movement. Movement, sheep following, handover and sale each require a separate outcome. A generated request for leave is speech, not a gate permission grant.

**Hidden.** Flood future, sheep compliance, visitor's intentions, market prices and later sale; no hidden “safe solution” label.

**Next authored circumstances.** Independent packets may supply shepherd seeing flock on the ridge, grower seeing damaged oats, and sale at market as reviewer-only fact. When the visitor returns, supply their greeting, the closed purse in their hand, the shepherd's own handover memory and the flock in view. The shepherd can address the visitor, `look→INSPECT(own visible flock)` or `rest→REST(dry rise)`. Omit sale/payment without a received report. Later R(visitor→shepherd): “I sold your one wool sack for eight coins; I have all eight for you.” This reported offer adds `payment→ACCEPT(visitor's offer of eight coins)`. Payment in shepherd's own hand is a further separately authored observation.

**Producers.** OBS/CREATURE/TEMP→water/flock; MEMORY/SPACE/TRAVEL/TIME→route and estimates; REPORT/INTENT/REL→offer/refusal/trust history; PROPERTY/ECO→wool/sale. Native evidence owners can retain reports; flood growth, flock travel, crop damage, market closure/clearing and sale attribution are missing producer contracts. No new simulation is required here; eventual producers must preserve these distinctions rather than emit “flock saved” or “market problem solved.”

### S50. The first winter on the pass

[Casebook source](../../../features/npc-behavior/livelihood.md#s50-the-first-winter-on-the-pass)

**C packet.** Focal mule driver; trigger: a courier stops at the pass house and asks the driver about a bed for the winter crossing. M: driver wants a year-round stopping place between valleys; has stayed through summer. As the autumn caravans began, the owner told the driver, “You can keep using the house and make up the beds as long as you stay.” O(now): house roof and stocked wood shelter are visible; road has light snow. R(courier→driver): courier expects to cross twice a week in winter and would pay for a bed. B: winter custom and road access remain uncertain.

**S delta.** R(courier) names one coin per night, not a guaranteed booking. PROPERTY: driver has six own days' food, not infinite winter supplies.

**Actions C/S.** `house→WORK(pass_house,prepare_one_guest_bed)`; `stores→INSPECT(own_food_store)`; `wood→WORK(own_shelter,stack_one_loose_log)` from the wood stacked and loose beside the driver's shelter; `valley→TRAVEL(valley_home,known_pass_road)`. Operating all winter is an intention requiring later supplies and decisions.

**Hidden.** Storms, courier arrivals, other households' choices and profit.

**Next authored circumstances.** Later O: courier arrives at the door and driver counts three days' food left. These are declared new circumstances, not earned inn revenue or travel simulation. Others do not automatically settle because driver stays.

**Producers.** REPORT/ECO→terms; MEMORY/INTENT→long pursuit; BODY/PROPERTY→food; TRAVEL/TIME/DEFINITION/CIVIC→seasonal access/settlement. Winter logistics, boarding commerce and household settlement need future authored owners; house existence alone does not produce a viable inn.

### S41. The first ship back from the far shore

[Casebook source](../../../features/npc-behavior/livelihood.md#s41-the-first-ship-back-from-the-far-shore)

**C packet.** Focal coastal pilot; trigger: foreign captain visits the quay requesting guidance for a ship offshore. O(now): captain stands beside pilot; ship lies outside inlet; pilot's own boat and one owned water cask are beside quay. R(captain→pilot): “Can you guide us to a harbor?” M: pilot has sailed both public harbor approach and private fishing inlet; local fishing boats use the latter. I: earn a living while retaining access for local boats. B: visitors' future intentions are unknown.

**S delta.** R(captain): ship carries cloth and seeks fresh water, no conquest claim or guarantee. O: water reaches the quay's high-tide notch. M: pilot previously guided a similar hull at that mark. B: believes this approach may work; this ship's precise draft remains unreported.

**Actions C/S.** `guide→TRAVEL(public_harbor,known_channel_as_pilot)` as an offered guiding intention; `provisions→OFFER(own_water,1_cask,captain)`; `quay→REST(fishing_quay)`. Speech can set a fee or withhold inlet details; the captain controls the ship.

**Hidden.** Foreign cargo beyond reports, crew decisions and later migration.

**Next authored circumstances.** Default R(captain→pilot): “Show us the public harbor; we will follow your boat.” This is agreement, not arrival. In a fresh port condition pilot hears glassmaker say, “May I come to see the kilns that made this cup?” while showing the cup. On a separate visit ashore, a deckhand tells the pilot, “My sibling lives here; I want to stay.” No passenger or crew decision follows automatically.

**Producers.** OBS/SPACE→ship/tide; MEMORY/TRAVEL→pilot knowledge; REPORT/ECO→request/cargo; DEFINITION→hull/channel feasibility. Ocean navigation, boarding and interport passage are missing gameplay producers. Travel intention does not move a ship, passengers or private route knowledge.

### S53. A nest in the cart they came to borrow

[Casebook source](../../../features/npc-behavior/livelihood.md#s53-a-nest-in-the-cart-they-came-to-borrow)

**C packet.** Focal carter; trigger: borrower points into loaned handcart. O(now, from beside cart): a nest with chicks sits beneath the handle against the cart bed. M(this morning): carter agreed borrower could use the cart for a delivery; carter had not seen the nest then. PROPERTY: carter also owns a wheelbarrow in the visible yard. B: effects of moving the nest are unknown.

**S delta.** O gives three chicks and an adult bird returning to the nest during the observation; wheelbarrow's empty tray can hold half the borrower's two visible sacks at once. No conservation duty or damage prediction is assigned.

**Actions C.** `look→INSPECT(cart_nest)`; `barrow→OFFER(own_wheelbarrow,1,borrower)` for this delivery; `cart→USE(own_cart,begin_moving_from_eaves)`. **S:** same menu; the known half-load capacity makes two trips a possible spoken proposal, without taking the borrower's sacks. Cart movement remains possible without declaring it good.

**Hidden.** Bird response and borrower's willingness to make two trips.

**Next authored circumstances.** Later supply observed empty nest and absent chicks, or continued occupancy. Absence alone does not establish fledging, death or a suitable new nesting place.

**Producers.** OBS/CREATURE→nest/occupants; MEMORY/REPORT→loan; PROPERTY/SPACE→cart/barrow/load. Generic custody exists; nesting lifecycle, disturbance and payload capacity need world definitions. Seeing chicks supplies evidence for a choice, never a prescribed refusal.
