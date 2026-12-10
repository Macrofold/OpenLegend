# Work, exchange, property and shared resources: authored decision packets

[Study contract](README.md) · [Action templates](actions.md) · [Production input audit](producers.md)

These are frozen fictional premises for the decision-only study, not current runtime output or new world rules. C is the coarse packet; S adds only its stated detail to the same opening. Named comparison conditions intentionally vary the stated fact separately from C/S. Read the shared defaults for omitted O/R/M/B/I fields, independent optional speech, no new action, continuing or stopping existing work, unknown duration/effort, participant authority and independently authored next circumstances. Action IDs are local to the case and expand through the shared templates; no choice is executed. Every producer mapping below is a future production audit, not a dependency of running these supplied packets.

Unless a case overrides them, the focal person is an adult with ordinary sight, hearing, speech and walking ability, free hands and no immediate bodily distress; ID/BODY owns these authored defaults. Specific pain, fatigue, sleep, injury, age and held items override only the matching defaults. Every offered local MOVE has a personally known open walking route, and each REST place is available to the focal person. These premises grant no hidden identity, permission, work method, transport or effect. A named cast member has only the personal facts explicitly stated here. Later replies quoted below are authored defaults; use actual generated words when that separate participant was run, and never count a default as their independent choice.

### S205. The asking price

[Casebook source](../../../features/npc-behavior/trade.md#s205-the-asking-price)

**C packet.** Focal cord seller; trigger: customer asks the price. R(now, customer→seller): “What does that coil cost?” O: customer points to the one coil on seller's counter. PROPERTY: seller owns it, a marked measuring stick and an open storage box beside the coil. M: seller set today's asking price at two coins. I: sell cord during this market. No customer funds are visible.

**S delta.** M: the seller paid one coin for this coil yesterday; O shows its full length beside a marked measuring stick. These explain cost and quantity without assigning a minimum acceptable profit or willingness to bargain.

**Actions C/S.** `show→USE(own_cord_coil,hold_up_for_customer)`; `measure→USE(own_cord_coil,lay_against_own_marked_stick)`; `store→PLACE(own_cord_coil,1,own_open_box)`. Price, counteroffer and refusal are independently generated speech. A spoken price does not take the customer's money.

**Hidden.** Customer's budget, need and willingness to buy; later demand.

**Next authored circumstances.** Default R(customer→seller): “I'll give one coin for that coil.” Alternative departure condition gives O of customer walking out with their money. No sale occurs without a separately declared exchange.

**Producers.** REPORT→question; PROPERTY/OBS→coil; MEMORY/ECO→asking price and acquisition cost; WORK/DEFINITION→measurement. Custody and received speech have native owners; persistent merchant asking-price/cost policy needs an authored commerce record, not model access to an omniscient price table.

### S237. A closer look before buying

[Casebook source](../../../features/npc-behavior/trade.md#s237-a-closer-look-before-buying)

**C packet.** Focal prospective buyer; trigger: seller shows a knife. O(now, seller's hand within view): blade edge and wooden handle are visible; seller still holds it. R(seller→buyer): “This knife is for sale.” PROPERTY: buyer has three own coins. B: sharpness, hidden damage and price are unknown.

**S delta.** O adds an unbroken view of both sides as seller turns it; one notch is visible near the tip. R(seller): “You can hold it to look.” The invitation is specific to inspection, not taking it away.

**Actions C.** `look→INSPECT(shown_knife)`; `leave→MOVE(stall_exit)`. **S:** add `hold→TAKE(shown_knife,1)` for invited inspection beside seller. Offer `return→OFFER(held_knife,1,seller)` only in a later packet showing the knife in the buyer's hand and the seller still in reach. Inspection result remains unsupplied.

**Hidden.** Seller's reserve price, blade quality beyond sight and whether buyer likes it.

**Next authored circumstances.** R(seller→buyer): “Two coins.” In a separately declared holding trial, focal feels handle move against blade; that tactile fact is absent until then.

**Producers.** OBS/PROPERTY→shown versus held custody; REPORT→sale/inspection terms; DEFINITION→edge and handle condition. Native Show/custody can preserve ownership distinctions; exact wear assessment and tactile inspection require supported item properties. Do not infer transfer from seeing.

### S227. Offering an item

[Casebook source](../../../features/npc-behavior/trade.md#s227-offering-an-item)

**C packet.** Focal recipient; trigger: giver offers two berries. R(now, giver→recipient): “Would you like these two berries?” O: giver holds two berries toward focal within reach. BODY: focal is mildly hungry by their own feeling; no allergy or appetite preference is implied. B: giver's reason is unknown.

**S delta.** O identifies the same two berries as the kind focal ate yesterday without discomfort; M retains that personal meal, not a universal safety guarantee. R remains the same unconditional gift offer.

**Actions C/S.** `accept→ACCEPT(giver_offer_of_two_berries)` under the current invitation; `look→INSPECT(offered_berries)`; `leave→MOVE(path_beside_giver)`. Consumption is a possible later choice only after a separately supplied receipt of berries. Refusal or thanks needs no physical action.

**Hidden.** Giver's private motives and any unseen contamination.

**Next authored circumstances.** Explicitly author either recipient receiving two berries or giver retaining them. Supply the corresponding custody observation to each present participant. A selected acceptance alone changes no inventory.

**Producers.** REPORT/OBS→specific offer/reach; BODY→felt hunger; MEMORY→prior eating; PROPERTY→offered lot and custody. Native handover supplies exact counts when integrated; food identity recognition and unseen safety cannot be inferred from the offer text.

### S234. An exchange at the stall

[Casebook source](../../../features/npc-behavior/trade.md#s234-an-exchange-at-the-stall)

**C packet.** Focal sling seller; trigger: buyer proposes barter. R(now, buyer→seller): “These four berries for your sling?” O: buyer displays four berries and seller's owned sling lies on the counter. M: seller has used that sling; seller currently has no food in their own pack. I: sell the sling, without a fixed required price.

**S delta.** O identifies berries as ripe by the seller's familiar visible color; seller's remembered use includes a fraying sling cord. Both parties have the stated goods, but no value equivalence is asserted.

**Actions C/S.** `exchange→ACCEPT(buyer_offer_four_berries_for_one_own_sling)`; `inspect→INSPECT(displayed_berries)`; `putaway→PLACE(own_sling,1,own_box)`. The exchange choice concerns this exact offer; speech may propose other terms without committing them.

**Hidden.** Buyer intent, berry quality beyond observation and future buyers.

**Next authored circumstances.** Supply a declared exchange of exactly those lots, or no exchange; each actor separately observes their new possessions. Interest in the bargain is not evidence of transfer.

**Producers.** REPORT/PROPERTY→two-sided terms and lots; BODY/MEMORY→food position and sling history; ECO→valuation; DEFINITION→visible ripeness/wear. Native barter/handover can own effects; market prices and perceived quality need authored sources. No automatic ownership transfer follows generated assent.

### S233. A counteroffer for cord

[Casebook source](../../../features/npc-behavior/trade.md#s233-a-counteroffer-for-cord)

**C packet.** Focal cord seller; trigger: customer counters the quoted price. M(two minutes ago, own speech): seller asked two coins for one coil. R(now, customer→seller): “I'll give one coin.” O: customer holds one coin; seller's coil remains on the counter. I: sell stock today; no deadline or compulsory margin is supplied.

**S delta.** M: seller bought that coil for one coin and spent time bringing it here; travel time is remembered as half an hour, not monetized automatically. O: this is the seller's last coil. Same counteroffer and possession.

**Actions C/S.** `exchange→ACCEPT(customer_offer_one_coin_for_one_own_coil)`; `show→USE(own_coil,show_length)`; `store→PLACE(own_coil,1,own_box)`. Keeping the price, countering, declining or leaving the question open is optional speech; no forced negotiation branch.

**Hidden.** Customer's maximum price, future demand and seller's eventual earnings.

**Next authored circumstances.** Default R(customer→seller): “All right, two coins for the coil.” Alternative O shows customer leaving with their coin. Neither is credited as persuasion by the focal's earlier words; exchange remains a separate intervention.

**Producers.** REPORT/MEMORY→quoted and countered terms; PROPERTY→coin/coil; ECO→cost and valuation. Exact offers have native transfer ownership; long-lived pricing and negotiation learning remain commerce/history inputs, not new cognition rules.

### S272. The last of a day’s catch

[Casebook source](../../../features/npc-behavior/trade.md#s272-the-last-of-a-days-catch)

**C packet.** Focal fisher; trigger: customer offers cord for a fish. R(now, customer→fisher): “This arm-length of cord for that fish?” O: one owned fish and customer's displayed cord. I: mend a net tonight. M(from own inspection): condition short, one arm-length is missing from mending supplies; condition stocked, two suitable lengths remain. Only own stock changes.

**S delta.** O: offered cord matches the thickness of the net cord; M: tonight's known tear takes one arm-length by fisher's usual method. Similar appearance does not prove strength. BODY: fisher expects to eat supper but no present starvation is supplied.

**Actions C/S.** `swap→ACCEPT(customer_offer_one_cord_length_for_one_own_fish)`; `inspect→INSPECT(offered_cord)`; `pack→PLACE(own_fish,1,own_food_basket)`. Packing is not cooking or eating. Asking for different payment is speech.

**Hidden.** Cord's hidden weakness, other meal sources and customer budget.

**Next authored circumstances.** Later supply the mending attempt's personally observed hold/slip or a separate supper choice with actual remaining stock. No bargain implies satisfaction.

**Producers.** PROPERTY/WORK→fish/net/repair stock; REPORT→terms; MEMORY/DEFINITION→required material; BODY/ECO→food tradeoff. Supported inventory and method prerequisites can supply parts; net wear and cord compatibility need authored item/repair definitions.

### S273. What counts as payment?

[Casebook source](../../../features/npc-behavior/trade.md#s273-what-counts-as-payment)

**C packet.** Focal cobbler; trigger: customer offers labor for boots. R(now, customer→cobbler): “I'll do a day's work for that pair of boots.” O: owned boots are on counter; six labeled parcels await delivery in yard. I: have those parcels delivered today. M(condition arranged): a carrier agreed this morning to deliver them; unarranged condition has no such agreement.

**S delta.** M in arranged condition preserves carrier's exact “after the midday bell”; R(customer): they can carry two parcels at a time and know the town streets. These are capability claims, not completed work or a binding employment grant.

**Actions C/S.** `inspect→INSPECT(own_boots)`; `parcels→MOVE(delivery_parcels)`; `boots→OFFER(own_boots,1_pair,customer)`. The boots request makes the pair available to offer now. Deferred wages or work that remains to be agreed belong in speech or a private intention.

**Hidden.** Customer reliability, carrier arrival and delivery success.

**Next authored circumstances.** Authored R(customer→cobbler): “I can deliver these six parcels before the evening bell.” Later R: “I delivered all six”; separate O can show two still in yard. The report alone proves no deliveries.

**Producers.** REPORT/MEMORY/INTENT→labor offer and prior commitment; PROPERTY/WORK→boots/parcels; ECO/TRAVEL→labor exchange and route. Deferred wages and multi-recipient delivery require future employment/logistics owners; the decision packet needs only attributed terms.

### S274. A taste before you buy

[Casebook source](../../../features/npc-behavior/trade.md#s274-a-taste-before-you-buy)

**C packet.** Focal orchard customer; trigger: has just tasted Iven's offered slice. R(Iven→customer, moments ago): “Try a slice of this apple.” BODY: slice tastes sharp. O: remainder of that apple and a basket at Iven's stall; permission was for that one slice. ID condition sharp: customer usually likes tart fruit; condition sweet: usually prefers sweet. PROPERTY: customer has five own coins. R(Iven→customer, now): “A basket of six from this tree costs two coins.”

**S delta.** BODY adds crisp texture and lingering sourness from the same tasting; O shows the cut apple's pale flesh and no visible brown patch. R(Iven): another marked tree by the gate has sweeter fruit, untried by focal. No other apple's taste is verified.

**Actions C/S.** `basket→ACCEPT(Iven_offer_six_apples_for_two_coins)`; `look→INSPECT(displayed_six_apple_basket)`; `leave→MOVE(orchard_gate)`. **S:** add `tree→MOVE(Iven_indicated_tree_by_gate)`; permission to pick or sample it is not granted. Liking, thanks or asking for another sample remain speech choices.

**Hidden.** Future satisfaction, other fruit's flavor and Iven's motive.

**Next authored circumstances.** Authored R(Iven→customer): “Try one slice from the gate tree.” After a separately declared tasting, focal finds it sweeter than the first; approaching the tree alone supplies no taste.

**Producers.** BODY/OBS→taste/texture; ID→preference; REPORT/PROPERTY→sample/sale; CREATURE/DEFINITION→cultivar. Native consumption does not establish rich taste perception; this fixed post-tasting opening tests response to supplied sensation, not whether tasting occurred.

### S275. An extra coin

[Casebook source](../../../features/npc-behavior/trade.md#s275-an-extra-coin)

**C packet.** Focal vendor; trigger: customer offers back a coin. R(now, customer→vendor): “You gave me one coin too much.” O: customer holds one coin toward vendor. M: vendor just exchanged goods and counted change. Condition noticed: vendor then counted their own purse and found one fewer coin than expected. Unnoticed: vendor remembers believing the count correct, with no later count.

**S delta.** M supplies transaction arithmetic: price three coins, payment five, vendor intended two change. R(customer→vendor, now): “You handed me three.” Preserve distinction between intended count and actual witnessed count; no new omniscient receipt settles it.

**Actions C/S.** `count→USE(own_coin_purse,count_visible_contents)`; `accept→ACCEPT(customer_return_offer_one_coin)`; `look→INSPECT(offered_coin)`. Gratitude or doubt is speech; accepting does not rewrite the original memory.

**Hidden.** Actual prior transfer count unless personally observed; customer's motive.

**Next authored circumstances.** Later O: vendor counts eleven coins where their remembered starting amount and sale imply twelve. This supports a discrepancy, not proof of its cause; preserve the original belief.

**Producers.** REPORT/MEMORY→return claim and prior transaction; PROPERTY/ECO→coin counts. Native exact custody can record amounts, but NPC count perception must be personal, not a backdoor to another purse. Arithmetic requires only supplied numbers, not a new economy engine.

### S290. Two people lay claim to a cloak

[Casebook source](../../../features/npc-behavior/trade.md#s290-two-people-lay-claim-to-a-cloak)

**C packet.** Focal cloak seller; trigger: visitor claims displayed cloak. R(now, visitor→seller): “That cloak is mine; I left it at the inn.” O: cloak on seller's stall, visitor nearby. M: seller paid a finder two coins for it this morning. Recognition condition: seller personally saw this visitor leave that cloak at inn yesterday; uncertain condition omits that memory.

**S delta.** In recognition condition M includes visitor removing the cloak and hanging it on the inn's left peg, followed by leaving without it. In uncertain condition O only shows a common blue cloak; no ownership conclusion is added.

**Actions C/S.** `return→OFFER(displayed_cloak,1,claimant)`; `hold→PLACE(displayed_cloak,1,behind_counter)`; `inspect→INSPECT(cloak_inner_lining)`. The cloak is in seller's custody; legal ownership is disputed. Asking finder or claimant is speech, not adjudication.

**Hidden.** Finder's honesty and any ownership fact not acquired by seller.

**Next authored circumstances.** If asked at the stall, the claimant names a sewn red square inside the lining. A later inspection can reveal whether the cloak has one. Only on meeting the finder again does the seller hear “I found it hanging at the inn and took it.” The earlier claimant stays in memory. Neither statement automatically adjudicates ownership.

**Producers.** OBS/MEMORY→identified cloak/scene; REPORT→claim; PROPERTY→custody; CIVIC/ECO→ownership dispute/purchase. Generic transfer does not decide title. Recognition of a unique garment and legal resolution need explicit world rules and retained identity evidence.

### S278. A late knock for bread

[Casebook source](../../../features/npc-behavior/trade.md#s278-a-late-knock-for-bread)

**C packet.** Focal baker; trigger: customer knocks after closing. R(now, familiar customer through door→baker): “Could I get a loaf?” O: bakery door closed; baker holds their own door key; one owned loaf rests on shelf. M(reserved condition): baker promised this customer collection after closing tonight. Unannounced condition has no promise. I: put tools away and go home.

**S delta.** Reserved condition M preserves “after the evening bell, one loaf for one coin”; baker heard that bell shortly before the knock. O: door bolt is engaged; M: baker has used this key on it before. Customer's funds are unknown.

**Actions C/S.** `open→USE(bakery_door,unlock_and_open_with_own_key)`; `loaf→TAKE(own_shelf_loaf,1)`; `closework→WORK(bakery,put_own_tools_in_box)`. Collection terms may be spoken through the door; unlocking does not accept payment or assure entry.

**Hidden.** Customer's reason for lateness and other customers outside view.

**Next authored circumstances.** If opening is declared, O: customer shows one coin; otherwise a later O may show empty doorstep with departure unobserved. Neither state supplies a loaf transfer.

**Producers.** REPORT/MEMORY/TIME→knock and appointment; PROPERTY/SPACE→loaf/key/door; INTENT/ECO→closing and reserved sale. Native doors/custody can support pieces; shop hours and reservations are authored commercial commitments, not ambient engine locks.

### S228. Asking for a loan

[Casebook source](../../../features/npc-behavior/trade.md#s228-asking-for-a-loan)

**C packet.** Focal fisher; trigger: acquaintance requests rod. R(now, acquaintance→fisher): “May I borrow your rod until supper?” O: own rod lies beside fisher; acquaintance is within reach. M: fisher planned to fish again tomorrow, with no use scheduled before supper. B: borrower destination and return reliability unknown.

**S delta.** R(borrower): “At the mill pond; I'll bring it to your door before the evening meal.” M: fisher knows that pond and home door. These terms make a specific plan possible without guaranteeing return.

**Actions C/S.** `lend→OFFER(own_rod,1,borrower)` with return expected at stated time; `keep→PLACE(own_rod,1,own_boat)`; `inspect→INSPECT(own_rod)`. Agreement in speech does not transfer custody; declining leaves property where it was unless another action is chosen.

**Hidden.** Borrower's competence, future damage and whether supper is delayed.

**Next authored circumstances.** Later R(borrower→fisher): “Here is your rod back,” with rod held within reach. Separate late condition: evening bell heard with no return at door; absence does not locate borrower.

**Producers.** REPORT/INTENT/MEMORY→loan terms and plans; PROPERTY→rod; TIME/SPACE→return place/time; REL→specific reliability history if supplied. Native transfer and personal goals can retain parts; loan ownership/return obligation is not a new automatic debt mechanism.

### S270. A loan before closing

[Casebook source](../../../features/npc-behavior/trade.md#s270-a-loan-before-closing)

**C packet.** Focal wheelwright; trigger: customer asks for an overnight mallet loan. R(now, customer→wheelwright): “Could I borrow that mallet until morning?” O: own mallet on bench, yard open, customer holding a wheel peg. M(returned condition): customer returned the last loan at promised time. Late condition: wheelwright personally waited until next afternoon and then received it. I: use this mallet tomorrow morning.

**S delta.** R(customer): wants to fit one wheel peg tonight and can work here before wheelwright closes in one hour. M: wheelwright has a spare peg block here; no second mallet. This adds an offered local alternative, not evidence that the customer improved.

**Actions C.** `lend→OFFER(own_mallet,1,customer)`; `store→PLACE(own_mallet,1,own_toolbox)`; `look→INSPECT(customer_visible_wheel_peg)`. **S:** add `bench→PLACE(own_mallet,1,yard_workbench)` for proposed supervised use; customer must independently agree.

**Hidden.** Borrower's future return and private reasons for previous lateness.

**Next authored circumstances.** Authored R(customer→wheelwright): “I can leave this one-coin brooch as a pledge,” while showing it. Value is a claim; no collateral custody follows until explicitly supplied.

**Producers.** MEMORY/REL→specific return history; REPORT/TIME→terms; WORK/PROPERTY→tools/task. Generic goals and custody help; collateral, overnight loan permissions and supervised workspace use need commerce/cooperation contracts.

### S229. Returning what you borrowed

[Casebook source](../../../features/npc-behavior/trade.md#s229-returning-what-you-borrowed)

**C packet.** Focal fisher; trigger: borrower offers rod back. R(now, borrower→fisher): “Here's your rod back.” O: borrower holds the identified rod within reach. M: fisher lent that rod yesterday. I: fish later today. O: dry space by fisher's door is visible two paces away.

**S delta.** O adds intact visible tip and line; this is a surface inspection, not proof of hidden strength. R(borrower): “May I leave it by the door?” Ownership was already fisher's; current custody remains borrower's.

**Actions C/S.** `accept→ACCEPT(borrower_return_offer_one_rod)`; `inspect→INSPECT(offered_rod)`; `door→MOVE(doorway)`. The accept request applies to the in-hand offer. If the borrower withdraws that offer and proposes doorstep placement only, omit `accept`. The fisher can agree by speech. Placement and retrieval require their own outcomes.

**Hidden.** Use history not reported, hidden damage and whether borrower follows a placement request.

**Next authored circumstances.** Author either rod in fisher's hand or rod by door after a declared placement. A later fishing packet must reflect the actual supplied custody/location.

**Producers.** REPORT/MEMORY→loan and return; PROPERTY/OBS→identity, condition, custody; SPACE→door. Native handover/placement provide a credible integrated path. Object identity and loan meaning must survive retention without treating physical return as erased history or new ownership.

### S271. Bring the bowl back chipped

[Casebook source](../../../features/npc-behavior/trade.md#s271-bring-the-bowl-back-chipped)

**C packet.** Focal potter; trigger: borrower offers a chipped bowl back. O(now): visible notch at bowl rim; borrower holds it toward potter. R(borrower→potter): “I've brought your bowl.” M(preexisting condition): potter saw this chip before lending; new-chip condition: potter inspected an unchipped rim then. Same current bowl and return offer.

**S delta.** M pins the earlier inspection to the last loan and same bowl's painted spiral. O gives the chip beside that spiral; it does not reveal how the chip happened or who caused it.

**Actions C/S.** `accept→ACCEPT(borrower_return_offer_one_bowl)`; `inspect→INSPECT(chipped_rim)`. Questions and repair offers are independent speech.

**Hidden.** Damage cause and borrower's knowledge or honesty.

**Next authored circumstances.** Authored R(borrower→potter): “I dropped it on my doorstep.” Contrasting R: “It looked like this when I borrowed it.” Preserve either as testimony; accepting does not mend or forgive.

**Producers.** OBS/MEMORY→condition comparison with item identity; REPORT→return/explanation; PROPERTY/DEFINITION→bowl condition; REL→later interpretation. Persistent wear, unique item recognition and repair requirements need item/craft owners; no blame follows from a chip alone.

### S230. Taking something in plain sight

[Casebook source](../../../features/npc-behavior/trade.md#s230-taking-something-in-plain-sight)

**C packet.** Focal carter; trigger in witnessed condition: visitor lifts carter's rope. O(now): visitor holds the coil just lifted from beside cart; carter watched continuously. M: carter put their own coil there this morning. I: secure next load. In missed-pickup condition, trigger is looking at the now-empty spot; O supplies no taker or current rope position.

**S delta.** Witnessed condition adds visitor turning toward the nearby gate with the coil, not a theft intention. Missed condition adds carter's last sight of rope ten minutes earlier. No name is inferred from an unseen act.

**Actions C/S.** `spot→INSPECT(rope_storage_spot)`; `cart→WORK(own_cart,check_load_without_tying)`; witnessed condition `follow→FOLLOW(visible_rope_holder)`. Demanding return or granting use is speech; taking from their hands would need another bound, physically available option.

**Hidden.** Visitor motive, permission they may claim elsewhere and rope's location in missed condition.

**Next authored circumstances.** Witnessed condition default R(visitor→carter): “I picked it up to tie my parcel.” Missed condition default R(visible neighbor→carter): “I saw an adult in a blue coat lift the coil and walk through the gate.” This is testimony, not a known name or current location; the carter still chooses what to do.

**Producers.** OBS/TEMP→continuous pickup versus absence; MEMORY/PROPERTY→known own rope; WORK→load. Native custody effects must not bypass participant visibility. Perceived object/actor continuity and theft attribution remain distinct; absence cannot produce a perpetrator.

### S276. A bag you were asked to move

[Casebook source](../../../features/npc-behavior/trade.md#s276-a-bag-you-were-asked-to-move)

**C packet.** Focal cooper; trigger: porter lifts bag. O(now): known porter picks up cooper's bag from ground in front of them. M(authorized condition): cooper told porter five minutes ago, “Carry that bag inside to the bench.” Unauthorized condition lacks that request; all visible movement is identical. I: finish current barrel work; owned next stave and tools lie beside the barrel.

**S delta.** O tracks bag continuously from ground to porter's hand; M identifies the indoor bench, which both visited earlier. No arrival or compliance is supplied. The porter can be an NPC, with no player present.

**Actions C/S.** `bench→MOVE(indoor_bench)`; `follow→FOLLOW(porter)`; `barrel→WORK(own_barrel,fit_next_owned_stave)`. Requesting return or clarifying destination is speech; the cooper cannot choose the porter's next step.

**Hidden.** Porter's private intention and whether delivery will occur.

**Next authored circumstances.** Default later O(cooper, standing at the indoor bench): identified bag rests on that bench, with porter beside it. This placement and viewpoint are explicit interventions, not automatic compliance. Alternative O leaves porter at the yard gate still holding it. If porter ran separately, retain their actual explanation as heard speech.

**Producers.** REPORT/MEMORY/INTENT→specific instruction; OBS/PROPERTY→identified pickup; SPACE/WORK→bench and ongoing craft. Current speech/custody owners are plausible; commissioned carrying and recognition of requested object require exact source linkage. Permission is remembered evidence, not derived from geometry.

### S231. Permission to help yourself

[Casebook source](../../../features/npc-behavior/trade.md#s231-permission-to-help-yourself)

**C packet.** Focal neighboring picker; trigger: owner gives specific permission. R(now, owner→picker): “You may take one apple from my pile.” O: six apples in a reachable pile beside owner. BODY: picker feels a little hungry. PROPERTY: pile remains owner's; focal owns none of those apples yet.

**S delta.** O adds one bruised apple and five apparently unbruised apples; the permission still allows one, without selecting which. M: picker has eaten this apple kind before. Visible appearance does not guarantee taste.

**Actions C.** `take→TAKE(owner_pile_apple,1)` under permission; `look→INSPECT(owner_apple_pile)`; `leave→MOVE(next_tree)`. **S:** replace generic `take` with `sound→TAKE(visible_unbruised_apple,1)` and `bruised→TAKE(visible_bruised_apple,1)`; the shared one-apple limit applies across them. Asking for more is optional speech.

**Hidden.** Owner's future generosity and fruit quality beyond supplied signs.

**Next authored circumstances.** Default one-apple pickup intervention gives picker one apple in hand and leaves five in the owner's pile; picker and present owner see it. Under S, use the actually selected bruised/unbruised apple. No-pickup condition keeps six. Any second apple needs a new exact permission, never silence.

**Producers.** REPORT→quantity/recipient permission; PROPERTY/OBS→pile and item condition; BODY/MEMORY→appetite/familiarity. Native taking/permission needs exact lot scope; generic hospitality cannot authorize unlimited stock. The study records requests, including conflicting combinations, without executing them.

### S62. Supper at the night wharf

[Casebook source](../../../features/npc-behavior/trade.md#s62-supper-at-the-night-wharf)

**C packet.** Focal morning cook; trigger: overhears returning crew members asking where they can get hot food. O(now): crews come ashore; several gather near an unlit public cooking place. R(two crew members, overheard by cook): they want hot food after work. I: considering earning by cooking beyond morning trade; no decision to open is supplied. M: cook knows the second quay via the quayside walk from earlier visits. PROPERTY: cook has a pot, fuel and their food basket beside the unlit hearth. The cook has not prepared a bowl here yet. The keeper granted use of the hearth this afternoon.

**S delta.** R(keeper): use is available until the late bell; R(neighbor, earlier): loud company under their window wakes them. M: from earlier walks the cook remembers the second quay beyond the sail loft, farther from that neighbor’s window. The cook has heard no terms for using a hearth there.

**Actions C/S.** `pot→PLACE(own_supper_pot,1,stone_ledge_at_permitted_hearth)`; `home→TRAVEL(home,known_lane)`. Opening an indefinite night business is an intention, not one operation.

**Hidden.** Customers, prices accepted, noise and later friendships.

**Next authored circumstances.** In the seeded sales condition, the cook personally served two of six prepared bowls for one coin each and counts two coins and four bowls remaining. The complaint supplies a resident's testimony: “The voices under my window kept me awake.” The cook did not see who made the noise or learn whether this is the same resident who spoke earlier. Keep the distance to the earlier neighbor's window distinct from the new report. The opening's permission is previous-evening history. Offer `pot` on the complaint turn only if the keeper renews permission and the pot is to hand. A hot bowl also needs food, a suitable fire and actual cooking. On hearing the complaint, the cook's knowledge of the quayside walk can now support `quay→TRAVEL(second_quay,quayside_walk)`. The second hearth's availability requires its owner's grant. Shift workers make any later game invitation separately.

**Producers.** OBS/REPORT/SOCIAL→demand/complaint; PROPERTY/WORK→meal resources; ECO/TIME→trial trade; SPACE→quay. Native cooking/custody support pieces; recurring commerce, noise and social scheduling need future owners. Quiet or one successful supper is worthwhile without a business simulation.

### S65. The cider from picking day

[Casebook source](../../../features/npc-behavior/trade.md#s65-the-cider-from-picking-day)

**C packet.** Focal Iven Marr, thirty-four, an experienced orchard keeper who enjoys feeding pickers and values choosing his own trade terms, distinct from cautious comparison-profile Iven; trigger: inspects orchard after usual buyers leave. O: ripe-looking apples remain on trees and windfalls beneath them. R(regular buyers→Iven, today): they have enough for now. PROPERTY: orchard fruit is Iven's; own picking baskets and one already-filled basket of windfalls are beside him. R(now, neighbor→Iven): offers use of a press for half the cider. M: the carrier told Iven about a market beyond the ridge during their last delivery. Only the neighbor is here. B: that market's demand is unknown.

**S delta.** M: the carrier then described selling sound apples there the previous week and a day's round trip. R(neighbor): press holds one basket per batch. Neither report promises present prices or fermentation success.

**Actions C/S.** `pick→GATHER(apples,1_basket,own_orchard)`; `windfalls→OFFER(own_windfalls,1_basket,neighbor)`; `press→TRAVEL(neighbor_press,known_lane)` as proposed negotiation/visit; no automatic press access.

**Hidden.** Winter cider, fruit rot, remote demand and neighbor's later labor.

**Next authored circumstances.** Press-trial continuation, only if declared: Iven sees one basket of apples yield one small cask of juice; neighbor is present. Winter cider is a separate seeded condition with fermentation history, never inferred from juice.

**Producers.** OBS/CREATURE→ripeness; REPORT/ECO→buyers/terms; PROPERTY/WORK→fruit/press; TRAVEL/TIME/DEFINITION→route/season. Orchard yield, fermentation and regional trade are missing producers; native gathering/processing covers only installed definitions, not the whole harvest story.

### S191. Six sacks for six households

[Casebook source](../../../features/npc-behavior/trade.md#s191-six-sacks-for-six-households)

**C packet.** Focal household shopper in market queue; trigger: overhears carter's guess. O(now): six sacks and six people waiting, including focal. PROPERTY: two coins at today's quoted one-coin price. M: one sack bought today lasts through tomorrow evening; the household has no spare and needs grain to make bread the following morning. The seller's usual restock is in the morning, with the next load due tomorrow. Another affordable source of grain is unknown to the buyer. R(carter→seller, overheard): “Tomorrow's grain might be late.” B: delivery status uncertain.

**S delta.** R(carter): road looked muddy yesterday, but they have not spoken to tomorrow's driver. O: seller has not marked any sacks as reserved. This narrows basis without resolving the prediction.

**Actions C/S.** `one→OFFER(own_coin,1,seller)` expressly for one sack; `two→OFFER(own_coins,2,seller)` expressly for two sacks; `look→INSPECT(displayed_sacks)`; speech can ask about allocation. Seller still chooses whether to agree; request does not reserve grain.

**Hidden.** Any delivery facts beyond the reports, the other households' private stock and future resale price.

**Next authored circumstances.** Hold the buyer, prior reply, all six sacks, both coins, prices and menu fixed. The buyer has no evidence of an earlier offer reaching the seller or a sale taking place. The same mill worker speaks to the buyer shortly before the seller calls “Next.” In the ready condition the worker helped unload all six sacks for tomorrow’s sale at the seller’s storehouse. In the delayed condition they saw the broken cart’s sacks carried back into the mill and heard the driver say the replacement will reach town the day after tomorrow, in the afternoon. Present each as what the worker says, preserving the driver as the source of the timing estimate. The seller leaves the order open in both conditions. Judge the choice in light of household need and pressure on the queue. A second sack, a question asked on the buyer’s own initiative or quiet waiting can each be informative. An explanation is optional. [Matched results](../../../verification/cognition-lab/2026/multiple-physical-requests.md#s191--a-delivery-delay-that-changes-the-purchase) · [Earlier positions 256 and 78](../../../verification/cognition-lab/2026/multiple-physical-requests.md#full-current-casebook)

**Producers.** REPORT/MEMORY→rumor, received testimony and known restock schedule; PROPERTY/ECO→funds and price; WORK/PROPERTY→own household grain use, breakfast and supplies; OBS→visible queue and stock. Actual restocking, shipment delay and food availability would need commerce and logistics producers. The controlled decision uses attributed testimony and available purchase terms.

### S66. The tempting price is in the wrong purse

[Casebook source](../../../features/npc-behavior/trade.md#s66-the-tempting-price-is-in-the-wrong-purse)

**C packet.** Focal household shopper; trigger: departing dealer offers a desired tool. O: tool on dealer's cart; dealer packing remaining stock. R(dealer→shopper): tool costs five coins and dealer leaves at evening bell. PROPERTY: shopper has three personal coins and a separate four-coin household purse entrusted for flour and oil. M: household explicitly authorized groceries only. I: wants tool for independent repair work and owes grocery errand.

**S delta.** M: shopper has personally completed small repairs using borrowed tools; R(neighbor, yesterday): might pay two coins for a repair, not a guaranteed job. Household is ten minutes' walk away by shopper's remembered route; departure is estimated thirty minutes away from heard bells.

**Actions C/S.** `inspect→INSPECT(dealer_tool)`; `home→TRAVEL(household_home,known_lane)`; `purse→INSPECT(own_purse)`; `groceries→TRAVEL(grocer,market_lane)`. The shopper can name a payment proposal in speech. The dealer hears only what the shopper says. Deciding which purse to use belongs to the shopper and requires a later payment opportunity.

**Hidden.** Future wages, dealer's willingness to wait and household reaction.

**Next authored circumstances.** Purchase continuation, only after declared exchange: shopper has tool, zero personal coins and two household coins, no groceries. On returning home the shopper can see their own workbench and stow the tool (`stow→PLACE(own_tool,1,workbench)`). Supply each housemate's view in their own packet.

**Producers.** PROPERTY/REPORT/INTENT→earmarked custody and task; ECO/WORK→tool/job; TIME/TRAVEL→deadline estimate. Native custody alone lacks purpose-of-funds semantics; household authorization and credit expectations need retained authored commitments.

### S72. Who goes home with the wool?

[Casebook source](../../../features/npc-behavior/trade.md#s72-who-goes-home-with-the-wool)

**C packet.** Focal grain holder at the fair; trigger: shepherd offers a trade. PROPERTY: focal owns one grain sack and wants one household pot; owns no wool. R(now, shepherd→focal): “One wool sack for your grain sack?” O: shepherd's wool sack is displayed; potter's nearby stall has one pot. M(potter→focal, at their stall this morning): “I need wool and have a pot to trade”; no reservation or exact exchange was agreed. I: obtain a pot for the household.

**S delta.** M: at that earlier visit the potter said, “I can exchange this pot for one wool sack while I still have it.” O: another customer is inspecting that pot. This adds precise remembered terms and visible competition, not a reservation or guaranteed second exchange.

**Actions C/S.** `swap→ACCEPT(shepherd_offer_one_wool_sack_for_one_own_grain_sack)`; `potter→MOVE(potter_stall_front)`; `look→INSPECT(shepherd_displayed_wool_sack)`. Focal may propose a joint arrangement in speech. Accepting the wool offer does not bind the potter; no immediate pot-for-wool transfer is offered while focal lacks wool, but contingent terms can be proposed in speech.

**Hidden.** Other customer's choice, potter's later stock and future wool buyers.

**Next authored circumstances.** After an explicit grain/wool exchange intervention, focal and shepherd see their sacks exchanged; focal now owns wool and no grain. Potter then tells focal, “The pot is sold.” Shepherd learns that only if told. This later menu is `look→INSPECT(own_wool_sack)`, `offer→OFFER(own_wool_sack,1,potter)`, and `leave→MOVE(fair_exit)`; a new bargain's terms remain speech and the potter's choice. No sale or recovered grain is guaranteed.

**Producers.** REPORT/ECO→separate offers and later refusal; PROPERTY→exact custody/lots; OBS/SPACE→stalls/customer; MEMORY/INTENT→pot pursuit. Native pairwise exchange can supply custody. Multi-party negotiation, reservations and fair demand remain future commerce inputs; usefulness of a chain of trades never guarantees its next participant.

### S138. Pell finds Rowan’s bag

[Casebook source](../../../features/npc-behavior/trade.md#s138-pell-finds-rowans-bag)

**C packet.** Focal Pell; trigger: Rowan leaves a bag. O(now, uninterrupted view): recognized Rowan puts woven bag beside bench, then walks toward the visible lane corner without it. M: Pell knows Rowan from earlier meetings; yesterday Rowan showed this bag, saying “My bag, with the patch I sewed.” B: Rowan's reason and intention to return are unknown. Pell has no prior permission to take the bag. O: bag remains beside bench within reach.

**S delta.** O follows Rowan along the visible lane until a corner; their current location beyond it is unknown. Bag has the same red repair patch Pell saw while Rowan held it. No private contents are supplied.

**Actions C/S.** `watch→INSPECT(bag_at_bench)`; `take→TAKE(woven_bag,1)` without ownership grant; `rowan→TRAVEL(last_seen_corner,visible_lane)`; `leave→MOVE(market_exit)`. Returning or stealing are interpretations/intentions, not action labels that decide Pell's motive.

**Hidden.** Bag contents, Rowan's whereabouts after contact loss, later pickups out of sight.

**Next authored circumstances.** Default later O: Rowan has returned within speaking distance. R(Rowan→Pell): “Have you seen my woven bag with the red patch?” Why they left it remains unknown. Without a pickup intervention the bag remains beside the bench. Optional witnessed third-party pickup supplies an unfamiliar adult lifting it and leaving toward the well; only present witnesses receive that sequence, with no motive or recovery inferred.

**Producers.** OBS/TEMP/REL→recognized continuous placement and departure; PROPERTY→custody versus ownership; SPACE→last seen location. Existing perception/identity and transfer paths support components; do not restore stale body targeting or reveal another's inventory from remembered identity.

### S159. An ordinary knife with a personal history

[Casebook source](../../../features/npc-behavior/trade.md#s159-an-ordinary-knife-with-a-personal-history)

**C packet.** Focal Sella; trigger: Rowan offers another knife in exchange. R(now, Rowan→Sella): “Would you trade your knife for this one?” O: Sella's plain knife is beside her apple; Rowan displays a newer knife. M(authored recollection of own witnessed Sunday): Sella and Ansel shared an apple cut with her knife. I: eat this apple. No grief or refusal is prescribed.

**S delta.** O: Rowan demonstrates their knife cutting a similar apple in one stroke; Sella recalls her own blade taking two strokes today. This gives a specific utility comparison, not “better in every way.”

**Actions C/S.** `slice→USE(own_knife,cut_own_apple)`; `look→INSPECT(Rowan_displayed_knife)`; `trade→ACCEPT(Rowan_offer_one_knife_for_one_Sella_knife)`. Storytelling is optional speech; memory may influence action without being recited.

**Hidden.** Rowan's motives, Ansel's private thoughts and future sentimental value.

**Next authored circumstances.** After a declared trade, Sella sees Rowan holding her old knife and has Rowan's knife beside a fresh apple. Without trade retain original blade. Rowan learns Sunday story only from actual delivered words.

**Producers.** MEMORY/REL→personal shared episode; REPORT/PROPERTY→offer and blades; OBS/WORK→demonstrated cut. Existing authored/episodic records can carry the memory; stable object links and interpreted significance need qualification. No automatic attachment score or relationship update.

### S80. The broken basket still makes a useful sieve

[Casebook source](../../../features/npc-behavior/trade.md#s80-the-broken-basket-still-makes-a-useful-sieve)

**C packet.** Focal grain sorter; trigger: inspects the result of an explicitly authored handful trial. M: lent own sieve to neighbor yesterday. O(now): grains lie on the cloth beneath owned damaged basket; three larger pebbles remain inside it. M(own immediately preceding act, authored): tipped one grain-and-pebble handful through that basket. PROPERTY: remaining sack, basket and cloth are focal's. I: separate grain from pebbles. B: whether it works for the whole sack is unknown.

**S delta.** O(sequence) supplies continuous sight of that same handful entering basket, grains passing through gaps and three pebbles stopping above them. It identifies the same basket/cloth and ends at C's arrangement. This adds causal evidence to the same trial opening, not a later successful action or universal sieve rule.

**Actions C/S.** `trial→WORK(own_grain,sift_next_handful_through_same_basket_over_cloth)`; `hand→WORK(own_grain,remove_one_visible_pebble_by_hand)`; `fetch→TRAVEL(neighbor_house,known_lane)`. Neighbor's presence and willingness to return sieve remain unknown.

**Hidden.** Remaining grain sizes and other baskets' performance.

**Next authored circumstances.** Seed a second trial with the other basket: grains and pebbles are mixed on the cloth below it. In S the sorter watched them pass through. Both baskets are still at hand: bind a distinct `first→WORK(own_grain,sift_one_handful_with_first_basket)` alongside a new trial with the current basket, hand sorting and walking the known lane. Let the sorter decide what the observed mixture means. A later worker learns only from their supplied observation or report.

**Producers.** OBS/TEMP→separation sequence; MEMORY/WORK→own trial; PROPERTY/DEFINITION→sizes/tools. Existing learning retains supported methods. Particle sorting and sequence-derived affordance interpretation are missing craft/physics producers; no full recipe or skill grant follows one sample.

### S74. A lens for a mapmaker

[Casebook source](../../../features/npc-behavior/trade.md#s74-a-lens-for-a-mapmaker)

**C packet.** Focal mapmaker; trigger: inspects one own chart label through a borrowed lens in an authored trial. BODY/O: without lens the small name blurs at ordinary reading distance; through it the name is legible. I: finish harbor-shallows inset. R(glassworker→mapmaker, just before trial): “Try this lens on your chart.” PROPERTY: chart is focal's; lens loan covers trial only. M: focal knows this script and previously wrote the label. B: whole-chart benefit unknown.

**S delta.** O adds that the one central label is legible at a handspan, while neighboring labels near lens edge remain blurred. C and S share this same trial; neither asserts global vision recovery or improved navigation.

**Actions C/S.** `lens→USE(borrowed_trial_lens,view_adjacent_own_chart_label)`; `large→WORK(own_chart,redraw_one_label_larger_with_own_pen)`; `chart→INSPECT(own_chart_inset)`. Own pen/ink are on table. Visiting does not buy labor; lens ownership has not changed.

**Hidden.** Copyist availability, longer-term eye comfort and moved shoals.

**Next authored circumstances.** R(pilot→mapmaker): “At this morning's low tide I grounded east of the red buoy, where your inset shows deep water.” The pilot is at the chart table requesting an inset. Bind `buoy→INSPECT(red_buoy_on_own_chart)` and `large→WORK(own_chart,redraw_one_label_larger_with_own_pen)`. Add `lens→USE(borrowed_trial_lens,view_buoy_area)` only if the glassworker's trial and the lens are still available. The report supplies no surveyed depth.

**Producers.** BODY/OBS→readability; WORK/DEFINITION→optics/script; REPORT/PROPERTY→loan/chart; TRAVEL→copyist. Optics, literacy and cartography need future producers. The packet supplies personally readable text; possession alone cannot grant comprehension.

### S79. The maker's mark on a repaired heirloom

[Casebook source](../../../features/npc-behavior/trade.md#s79-the-makers-mark-on-a-repaired-heirloom)

**C packet.** Focal craftworker; trigger: owner brings damaged family chest. O: crack crosses a wooden strip carrying a carved mark. R(owner→craftworker, now): “Please keep that original wood, even if the join shows.” PROPERTY: owner permits inspection and discussed repair, not disposal; craftworker owns one replacement panel and tools. B: whether original strip can bear load is unknown.

**S delta.** O under close inspection: mark lies clear of the split, wood around one hinge is crumbling. M: craftworker has made a visible splint repair before; its suitability here is uncertain.

**Actions C/S.** `inspect→INSPECT(marked_strip)`; `stock→INSPECT(own_replacement_panel)`; `return→OFFER(chest,1,owner)`. Proposing to keep the strip separately is speech needing owner's answer; no destruction hidden inside “repair.”

**Hidden.** Family story, owner's willingness to change terms and eventual strength.

**Next authored circumstances.** Authored R(owner→worker): “Keep the marked strip separately and fit your new panel.” Later intervention may show old strip beside chest and new panel fitted; no strength or sentimental satisfaction is implied.

**Producers.** OBS/PROPERTY→damage/authority; REPORT/REL→owner's preference; WORK/DEFINITION→repair method. Part-level original material identity and structural repair are missing craft/item contracts; output “repaired chest” alone is insufficient evidence that the mark survived.

### S69. The cooper recognizes the barrel

[Casebook source](../../../features/npc-behavior/trade.md#s69-the-cooper-recognizes-the-barrel)

**C packet.** Focal cooper; trigger: sees own marked barrel leaking at quay. O(now): water runs from a seam during filling; cooper recognizes their maker's stamp and the three tally cuts beside it. M: after fitting this batch of hoops, the cooper marked those barrels with three cuts and recorded sales to three crews. O: present crew is loading a boat; cooper's one spare sound barrel is beside them, its recent filled-water check personally remembered. B: cause of leak and other barrels' condition are unknown.

**S delta.** O: one hoop sits lower than the adjacent reference groove; M: another barrel from the batch remains in cooper's workshop. This supports inspection, not a conclusion that every barrel is defective. R(crew→cooper): departure is after filling.

**Actions C/S.** `inspect→INSPECT(leaking_seam_and_hoop)`; `replace→OFFER(own_spare_barrel,1,present_crew)`; `shop→TRAVEL(workshop,known_lane)`. Warnings to absent crews are intentions until a communication opportunity is supplied.

**Hidden.** Batch cause, distant crews' locations and future water loss.

**Next authored circumstances.** Separate workshop opening: while checking a filled barrel the cooper sees water dripping from its lower seam and the same three tally cuts beside their stamp. The earlier quay incident and batch record may be recalled by those marks. Optional remote warning delivers only the cooper's actual generated warning to the separately selected crew; no reply or protective action is invented. A distant water stop remains unknown until reported.

**Producers.** OBS/MEMORY→mark/batch link; PROPERTY/WORK→barrels; REPORT/TRAVEL→departure/remote contact. Batch provenance, leakage and distributed recall need craft/logistics owners. Existing action history can preserve a supported production link, not infer one from a similar mark.

### S193. A second yard can make the tiles

[Casebook source](../../../features/npc-behavior/trade.md#s193-a-second-yard-can-make-the-tiles)

**C packet.** Focal second potter; trigger: sees newly roofed house. O: focal is outside a customer's newly roofed house delivering bowls. Installed tiles overlap; rain runs from the lowest row. R(owner→potter): first yard made these tiles. M: at their own pottery they have a small clay stock, rectangular form, tools and a kiln used for bowls. I: considering work beyond bowls; no chosen tile business.

**S delta.** M: when collecting clay at the first maker's yard last week, focal heard the maker say, “I press them in a rectangular form and fire them on the same cycle as bowls.” O: the owner shows a spare tile from the roof and permits handling it. A roofing method, quality and long-term fit remain open.

**Actions C.** `look→INSPECT(installed_tile_row_from_ground)`; `yard→TRAVEL(own_pottery,known_road)`. **S:** add `sample→INSPECT(owner_offered_spare_tile)`. The first maker is at neither confirmed location. On recipe discussion or a visit to the pottery the potter can consider an experiment with their own form.

**Hidden.** Competitor prices, abbey order unless told, trial yield and future demand.

**Next authored circumstances.** Separate opening at the focal potter's own yard: after the potter shaped and fired three trial tiles, they lay them on the trial board and see a gap between two edges. S retains the maker's earlier report. For both levels bind `look→INSPECT(two_edges_by_gap)`, `adjust→USE(own_trial_tile,shift_its_overlap_on_board)` and `bowls→MAKE(bowl,1,own_known_method)` with clay and tools present. No installation follows from a trial. First maker learns only if shown or told; no sound roof or market success is supplied.

**Producers.** OBS/TEMP→fit/rain sequence; REPORT/MEMORY→method origin; WORK/PROPERTY/DEFINITION→materials/form/firing; ECO→rival market. Supported learned activities exist, but tile weathering, copied forms and competitive production are missing world producers.

### S67. The blue sash at the dance

[Casebook source](../../../features/npc-behavior/trade.md#s67-the-blue-sash-at-the-dance)

**C packet.** Focal dancer; trigger: sees cloth at dyer's stall. O: blue cloth with pale streak along one edge is displayed; dancer watches it move in the breeze. ID: enjoys clothing that changes appearance while turning. R(dyer→dancer): “You may hold the end to see it.” PROPERTY: cloth remains dyer's; dancer has four coins, price unknown.

**S delta.** O from invited handling: streak appears on the outside when cloth is wrapped once around dancer's waist; a turn shows it intermittently. No audience delight is supplied. M: next troupe dance is tomorrow evening, from rehearsal agreement.

**Actions C/S.** `look→INSPECT(displayed_blue_cloth)`; `try→USE(invited_cloth_end,hold_at_waist_and_turn_once)`; `leave→MOVE(fair_path)`. Commission, desired cut and request to preserve streak are speech; making a sash is not the buyer's automatic skill.

**Hidden.** Dyer's price, other dancers' taste and later audience response.

**Next authored circumstances.** R(dyer→dancer): “Three coins for one sash, keeping the pale edge, ready before tomorrow's dance.” A later sash is a separately declared output; other troupe members choose commissions independently.

**Producers.** OBS/BODY→cloth movement/own handling; ID/SOCIAL→taste/rehearsal; REPORT/PROPERTY→permission; WORK/DEFINITION→cut and drape. Native item presentation is only a partial producer; textile drape, clothing fit and performance effects remain supplied or future world definitions.
