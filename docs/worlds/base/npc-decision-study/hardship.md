# Controlled decisions: hardship

[Study contract](README.md) · [Action families](actions.md) · [Production assumptions](producers.md) · [Source chapter](../../../features/npc-behavior/hardship.md)

C/S retain the same person, bodily circumstances, resources and obligations unless a declared condition changes them. O/R/M/B/I keep observations, reports, memories, beliefs and intentions distinct. Disposition maps to ID; explicit health/hunger/capacity maps to BODY. Missing slots mean none supplied. Local closed IDs bind only the stated primitive, with unknown cost/time/success unless specified. Long travel/participation is an intention. Speech remains independent and another person controls their own reply. Next updates are separately authored interventions compatible with the actual choice, or fresh seeded conditions; they are never automatic request outcomes. Seasonal follow-ups do not simulate a season.

All requirements in **Actions C/S** bind both sets; S exposes their finer descriptions without changing their underlying availability unless stated. Other S additions are explicitly extra acquired information about the same circumstances. Action/body/ownership premises written there are authored packet fields, not facts inferred from a title. Named cast references identify the source of the listed facts only; no additional biography is implicitly loaded. A next update is a declared Lab intervention, never an automatic effect of selecting an action; incompatible outcomes are separate seeded conditions.

### S206. A question for the whole table

[Source](../../../features/npc-behavior/hardship.md#s206-a-question-for-the-whole-table)

**C packet:** focal diner, sociable practical adult, mildly hungry, uninjured; trigger: hears public food appeal. R: visitor → people at table including focal, now, asks whether anyone can spare cooked fish. O: focal sees two cooked fish on own plate and visitor within speaking distance. I: eat supper. **S delta:** Information refinement: focal has finished half of one meal and personally counted two untouched fish remaining; hears visitor clearly from two seats away. Another diner has looked up but not answered. Unheard condition removes the appeal and reaction cue, retaining own food/current meal; no automatic public-call eligibility is implied.

**Actions C/S:** `offer` → OFFER(cooked fish,1,visitor); `eat` → CONSUME(own cooked fish,1); `seat` → REST(own table seat). S binds one whole fish rather than unspecified food and keeps one on plate if that quantity is later supplied as transferred. No present transfer is inferred.

**Hidden/next:** Other diners' private choices stay hidden. Default next: another diner tells visitor ‘I can spare one,’ within focal's hearing, but no transfer is yet supplied. Visitor replies ‘Thank you.’ The responding diner’s earlier silence is no longer current. Focal knows of an offer, not a completed meal; their own stock remains unchanged absent a supplied transfer. **Producers:** appeal→REPORT; plate→OBS/PROPERTY; meal→INTENT. PS04 public-appeal intake and handover owners are separate; authored hearing does not qualify actual audience detection or voluntary response scheduling.

### S296. Taking supper from a rival

[Source](../../../features/npc-behavior/hardship.md#s296-taking-supper-from-a-rival)

**C packet:** focal neighbor, proud adult, hungry but mobile, uninjured; trigger: rival places a fish within reach and offers it. O: focal sees one cooked fish on the shared table now. R: rival → focal, now, “You can have this fish.” M: years of competing for the same stall customers, with mutual quarrels. I: find supper. **S delta:** Information refinement: focal sees steam from the fish and remembers last eating yesterday; offerer states ‘No payment and no favor owed.’ Rival/friendly condition changes only shared social history. Fish is on a clean shared plate within one hand's reach, not still held by offerer; no hidden contamination or gratitude rule.

**Actions C/S:** `fish` → TAKE(offered cooked fish,1); `seat` → REST(current seat); `away` → MOVE(table exit). S binds fish to the just-heard offer and known one-handed pickup. Eating becomes a later `CONSUME(fish,1)` offer only after a supplied custody update; requesting pickup is not eating. Sharing an invitation remains speech.

**Hidden/next:** Donor motive stays hidden. After a compatible pickup request, default supplied outcome puts fish on focal's plate and donor walks toward the door. Both see the custody change; neither acquires reconciliation. A later eating update is separate, and prior unobserved B24 behavior remains unavailable. **Producers:** offer→REPORT/SOCIAL; food→PROPERTY/OBS; rivalry→MEMORY/REL. Existing pickup/offer consumers need exact permission/custody discovery; changed relationship after accepting food remains unestablished. Historical B24 contains no recipient behavior to reuse as an expected answer.

### S165. The seed bin at suppertime

[Source](../../../features/npc-behavior/hardship.md#s165-the-seed-bin-at-suppertime)

**C packet:** focal crofter, conscientious adult responsible for household, hungry after two nights, mobile; trigger: evening food decision. O: own bin contains four measured portions of barley, no other food seen. M: saved those four portions for spring planting; neighbor lives next door. I: feed household and sow the small field. B: using a portion leaves less seed, based on own planting experience; no exact crop prediction. **S delta:** Information refinement: crofter has personally measured four seed portions and recalls that three were enough for the smaller strip last spring. Own pot, water and lit hearth are ready. Hunger/stock remain unchanged; this adds an experienced smaller-sowing alternative, not a prediction of this year's yield. Supper condition adds a real attributed offer only.

**Actions C/S:** `cook` → MAKE(cooked barley portion,1,known pot recipe); `neighbor` → MOVE(neighbor's doorstep); `bin` → INSPECT(own seed bin). S binds one barley portion, own pot, water and lit hearth, all supplied as present; cooking does not feed anyone yet.

**Hidden/next:** Yield and neighbor generosity stay hidden. Default next: neighbor tells crofter ‘I have two cooked portions to share tonight.’ The food offer reaches crofter; household has not eaten yet. A spring seed shortage packet must preserve any explicitly supplied earlier consumption, never subtract seed from a mere cooking request. **Producers:** hunger/stock→BODY/PROPERTY; experience→MEMORY; goals→INTENT; recipe→WORK/DEFINITION. Agriculture, seasonal sufficiency and crop-share contracts are future ECO owners, not native consequences of a chosen cooking attempt.

### S199. Who puts the first sack in the winter store?

[Source](../../../features/npc-behavior/hardship.md#s199-who-puts-the-first-sack-in-the-winter-store)

**C packet:** focal grower, independent adult who values neighbors, uninjured and adequately fed; trigger: neighbor proposes common reserve. O: grower has one spare sack at their door. R: neighbor → grower, now, offers dry loft for any hungry household, including noncontributors. The grower sees its open stair beside their door and hears the neighbor say, “You can look inside now.” M: coat seller quoted a price equal to this sack's expected sale value. I: replace worn coat. B: reserve might help in winter, no guarantee about keeper. **S delta:** Information refinement: neighbor says contributors may inspect loft and two named households will share its key; grower previously saw loft stay dry in rain. Coat seller's quote was yesterday and no sale is agreed. Same stock/need; key-sharing is a proposed term, not guaranteed future access.

**Actions C/S:** `grain` → OFFER(spare sack,1,neighbor); `loft` → INSPECT(neighbor's offered loft); `market` → TRAVEL(market,known village road). The grower can lift the sack. Looking now concerns the open loft and does not imply future key access. The price is a prior quote.

**Hidden/next:** Future reserve/keeper conduct stays hidden. Default winter seed: grower receives hungry household's report ‘The keeper would not open the loft for us.’ Underlying grain stock is reviewer-only. If linked as continuation, record actual contribution terms and supplied intervening custody separately; otherwise label this fresh winter condition. **Producers:** stock→PROPERTY; terms→REPORT/CIVIC; open stair→OBS/SPACE; coat→MEMORY/ECO; purpose→INTENT. Shared reserves, key governance and hunger eligibility are incomplete civic/economic integrations; stock exists independently of fair distribution. Successful feeding can end the immediate problem.

### S167. The salmon come back

[Source](../../../features/npc-behavior/hardship.md#s167-the-salmon-come-back)

**C packet:** focal downstream fisher, practical adult supporting a household, uninjured; trigger: sees salmon pass reopened channel. O: focal sees fish swimming upriver now and own net beside bank. M: household endured a lean winter. R: visiting upriver fisher → focal, hopes to show grandchild a salmon in home pool. I: obtain food while run lasts. **S delta:** Information refinement: focal sees salmon pass continuously for five minutes but cannot count the total run; remembered lean winter made dried fish valuable. Visitor says grandchild has never seen the home-pool run. Same hunger/history; trader condition adds one grain sack for three fish, not a guaranteed catch.

**Actions C/S:** `partial` → USE(own net,set across near half of channel); `full` → USE(own net,set across full narrow channel); `watch` → INSPECT(upstream passage). S states authored net fits either span and focal can place it from bank; yield, exhaustion and downstream effects remain unknown.

**Hidden/next:** Remote arrivals and catch stay hidden. Default next: after a separately supplied catch of three fish, trader repeats the grain offer to focal. Upriver fisher later receives O of one salmon entering home pool; downstream focal receives no automatic news. Neither observation establishes population recovery. **Producers:** fish/passage→OBS/SPACE; winter→MEMORY; wish/trade→REPORT; net→PROPERTY/WORK. Salmon migration, net capture and ecological impact are future CREATURE/ECO/DEFINITION capabilities; all-channel netting is a placement attempt, not “catch every salmon.”

### S168. A cow winters over the ridge

[Source](../../../features/npc-behavior/hardship.md#s168-a-cow-winters-over-the-ridge)

**C packet:** focal dairy farmer, affectionate practical adult, uninjured; trigger: neighbor offers winter stall. O: farmer sees spoiled hay and own cow at gate. M: raised this cow and wants her with herd in spring. R: neighbor → farmer, has dry hay/empty stall and offers winter keeping for two cheeses next season; buyer offers five coins to purchase cow outright. I: feed cow through winter without losing her permanently. **S delta:** Information refinement: farmer estimates counted dry hay will last one week from prior feeding and knows winter lasts longer; neighbor offers return of this named cow in spring, while buyer explicitly requests permanent ownership. Same affection and prices; neighbor's available hay remains testimony. These exact terms make custody and sale comparable without assuming either agreement.

**Actions C/S:** `stall` → TRAVEL(neighbor's farm,ridge path); `feed` → TEND(cow,present one owned hay bundle); `cow` → INSPECT(cow). S binds known ridge path and farmer's available bundle; animal feeding/care is an uncertain interaction, not consent to transfer ownership. Accepting either quoted bargain remains optional speech/commitment.

**Hidden/next:** Winter survival/host attachment stay hidden. Default spring seed: host asks farmer ‘May I buy her for five coins?’ Farmer's packet retains the explicitly selected loan or sale terms, and receives no automatic return. The cow's supplied healthy presence belongs to those actually at the host's gate. **Producers:** animal/stock→OBS/PROPERTY; history→MEMORY/REL; terms→REPORT/ECO; purpose→INTENT. Livestock custody, winter nutrition and dairy contracts are future CREATURE/CARE/ECO owners; physical possession never silently decides title.

### S169. One sack before the mill closes

[Source](../../../features/npc-behavior/hardship.md#s169-one-sack-before-the-mill-closes)

**C packet:** focal porter, dependable adult needing wages, uninjured, able to carry one sack; trigger: competing delivery requests. R: baker offers one coin now; household says its own sack is tonight's only food and offers one coin tomorrow; haying foreman offers one coin today. O: both labeled sacks at mill. B: own experience permits one foot trip before announced closing. I: earn today's living. **S delta:** Information refinement: own past trips take about half an hour and announced closing is forty minutes away; both sacks weigh what focal can individually carry. Household explicitly authorizes collection, as does baker. Same wage/food facts. Cart condition adds one available cart whose rated capacity fits both, not a mandatory helper.

**Actions C/S:** `baker` → TAKE(baker's sack,1); `family` → TAKE(household's sack,1); `haying` → TRAVEL(hayfield,known lane). Each owner has explicitly authorized focal collection in their request. Cart condition in either representation adds `both` → WORK(cart loading,load both named sacks); delivery remains a later intention/update, never included in pickup.

**Hidden/next:** Others' childcare/work choices stay hidden. Default next: household tells focal ‘The player brought our sack; we have it now.’ Focal receives a report, while the household’s own packet has witnessed delivery. The porter still knows they can carry one sack per trip on foot. The baker’s sack remains visible at the mill. The household’s sack is no longer an offered pickup. The baker and haying opportunities remain as supplied. **Producers:** requests→REPORT/ECO; sacks→PROPERTY; capacity/estimate→BODY/TRAVEL/TIME; wages→INTENT. Delivery scheduling, childcare and multi-load cart work remain incomplete WORK/CARE owners. Practical help may remove the conflict.

### S170. Sell the cart or make another season of it?

[Source](../../../features/npc-behavior/hardship.md#s170-sell-the-cart-or-make-another-season-of-it)

**C packet:** focal carrier, resourceful adult, uninjured and able to pull small loads; trigger: new offers after losing ox. O: own empty cart in yard. M: ox died; previous bulk route earned less than its costs without ox. R: wheelwright offers four coins for cart; two farms request weekly carriage; first offers ox use for one load carried free. I: earn a sustainable living. **S delta:** Information refinement: carrier's own records show last hand-pulled bulk trip cost a day's labor for one coin, versus two coins previously with ox. First farm offers ox only for the next market day and wants its single load included. Same loss/offers; prospective profit and animal availability beyond that day remain unknown.

**Actions C/S:** `cart` → INSPECT(own cart); `farm` → TRAVEL(first farm,known road); `trial` → WORK(own cart,load one small parcel). S binds own parcel and hand-pull capacity, with earnings unknown; borrowing needs the farm's separate agreement and animal delivery. Selling or promising work is speech/commitment, not a selected complete business plan.

**Hidden/next:** Demand/profit stays hidden. Default next: first farm says ‘We still have the load and ox for tomorrow; can you take one paid parcel from our neighbor too?’ Only carrier receives this offer. The neighbor's one paid parcel is additional to the farm's free load. A successful route, borrowed ox custody and actual earnings require separate compatible supplied outcomes. **Producers:** ox loss/costs→MEMORY/ECO; offers→REPORT; cart→PROPERTY/WORK; pursuit→INTENT. Route economics, lending animals and recurring service agreements are future transport/economic owners; old inability at bulk loads does not imply no livelihood alternatives.

### S166. A fire on the street where you live

[Source](../../../features/npc-behavior/hardship.md#s166-a-fire-on-the-street-where-you-live)

**C packet:** focal sailmaker, responsible adult, uninjured and awake; trigger: sees smoke before dawn. O: focal stands outside the loft threshold, sees smoke from its doorway and partner awake beside them; the street behind is clear and flame extent unknown. M: loft contains household bed and customer sailcloth. I: protect partner and finish paid sail. **S delta:** Information refinement: sailmaker sees a small flame at doorway edge, own full bucket within arm's reach and cloth roll just outside smoky interior; partner says ‘I am awake; I can walk.’ Same fire stage and belongings. The known accessible cloth avoids inventing an unsafe interior pickup or hidden survivor.

**Actions C:** `out` → MOVE(clear street); `look` → INSPECT(doorway from outside threshold). **S:** the same two, plus `water` → USE(own filled bucket,lift and pour onto visible doorway flame) and `cloth` → TAKE(sailcloth roll,1). S supplies the bucket at the outside threshold and cloth within immediate reach and carrying capacity. C has no visible flame, bucket or cloth pickup offer; no action enters the smoky interior.

**Hidden/next:** Spread/neighbor choices stay hidden. Default supplied next: neighbor reports ‘I doused the doorway; the flame is out,’ while sailmaker sees smoke thinning. Partner hears report if present. Cloth condition is supplied separately as intact outside; no building-wide safety or credit for focal's chosen attempt is inferred. **Producers:** smoke→OBS; belongings→MEMORY/PROPERTY; concern→INTENT/REL; access→SPACE. Fire spread, smoke exposure and firefighting are future world/CARE owners; controlled selection does not qualify rescue or building damage. A small fire can simply be put out in a supplied compatible continuation.

### S171. A dry bed leaves the loom idle

[Source](../../../features/npc-behavior/hardship.md#s171-a-dry-bed-leaves-the-loom-idle)

**C packet:** focal weaver, industrious adult, uninjured, family sheltered; trigger: fuller offers space. O: weaver stands with fuller in the town-hall passage, between the open store holding their accessible intact loom and the offered room across the passage. No work area is assigned. M: cottage wall collapsed; family accepted dry beds at hall. R: fuller → weaver, now, offers one week's workshop space for three coins, equal to food budget, and says the weaver may examine the room now. I: resume weaving and feed household. **S delta:** Information refinement: fuller offers a ground-floor room with doorway wider than the loom and says rent starts tomorrow; weaver remembers measuring loom's width. Family already has seven nights' hall beds. Same rent/food budget, with concrete suitability evidence rather than an implied whole workshop or guaranteed buyers.

**Actions C/S:** `room` → INSPECT(fuller's offered room); `job` → MOVE(hall's public hiring board); `loom` → INSPECT(own loom). The hiring board is in the hall's public passage on the weaver's known route. Supply a readable notice separately before treating job terms as known. Accepting space/rent or offering cloth remains optional speech.

**Hidden/next:** Buyers/fuller's flexibility stay hidden. Default next: another resident offers the weaver an empty ground-floor room free for one week, gives its location just down the passage and says it can be inspected now. Add `free-room→INSPECT(resident's offered room)` at both levels. Successful inspection needs separately supplied observations. Weaver hears the terms without accepting by implication. If accepted, loom installation and first woven cloth remain separately supplied results rather than completion of a verbal agreement. **Producers:** displacement→MEMORY; bed/loom→PROPERTY/OBS; room and board access→SPACE; rent→REPORT/ECO; purposes→INTENT. Tenancy, workspace suitability and loom production are future CIVIC/WORK/DEFINITION instances; dry shelter does not supply a productive workshop. Family independently decides later residence.

### S173. Seats on the spring cart

[Source](../../../features/npc-behavior/hardship.md#s173-seats-on-the-spring-cart)

**C packet:** focal displaced weaver, thoughtful adult, uninjured; trigger: receives spring return news. R: village messenger → weaver, now, says cottage habitable and cart runs tomorrow; family member says their town job is steady and they want to keep it. M: cottage and former neighbors from living there. I: see own home again; no settled household relocation decision. **S delta:** Information refinement: messenger says cottage roof and two rooms were inspected yesterday, but lane remains muddy; cart has one seat for focal at tomorrow's morning bell. Family member's town work pays weekly and they have not asked to leave. Same homes/relationships; finer evidence does not decide permanent residence.

**Actions C/S:** `cart` → JOIN(tomorrow's village cart,passenger); `work` → WORK(current borrowed loom,weave next row); `family` → MOVE(family's nearby room). S binds one offered seat for focal only, current weaving permission and accessible family room; joining is intention, not relocating household or loom. Damaged condition changes only messenger's report to “repair still needed.”

**Hidden/next:** Cottage truth/family decisions stay hidden. Default next: family member tells weaver ‘Visit if you like; I want to stay for this week's work.’ Focal receives it. A separately supplied day-visit packet shows cottage's actual condition to focal only; a visit does not move their household. **Producers:** news→REPORT/TRAVEL; home→MEMORY/REL; desire→INTENT; loom→WORK/PROPERTY. Household migration, habitability and transport seats are incomplete social/space owners; one person's return must not move all family members or erase their town commitments.

### S175. The room above the cooperage

[Source](../../../features/npc-behavior/hardship.md#s175-the-room-above-the-cooperage)

**C packet:** focal parent's friend, caring but financially strained adult, uninjured; trigger: bereaved teenager asks help reaching aunt. R: youth → friend, now, wants aunt's offered home a day away; aunt's letter, previously read, offers a place; cooper offered room/apprenticeship and a one-coin recruiting fee to friend. M: knew late parent; local custom permits youth's choice. I: provide temporary shelter. **S delta:** Information refinement: youth repeats ‘I want my aunt's home, not an apprenticeship now’; aunt's dated letter offers a bed without wages or a term of service. Cooper's recruiting fee is paid only if youth enrolls. Same lawful choice and friendship; the incentive belongs to focal, not youth consent.

**Actions C/S:** `fare` → OFFER(own coin,1,youth); `road` → TRAVEL(aunt's village,known road); `letter` → USE(paper and pen,write aunt). S supplies one owned coin sufficient for quoted fare and own writing ability; letter delivery and escort require separately declared participation, not compelled youth movement.

**Hidden/next:** Aunt/cooper future choices stay hidden. Default next: aunt's messenger tells friend and youth ‘She can meet you at the ferry tomorrow.’ In both conditions, the messenger gives the meeting point without directions to the ferry. The friend still knows the road to the aunt's village. Youth chooses whether to go. Attendance/arrival are separately supplied; a later changed preference creates a new decision, not authority for friend to revise it privately. **Producers:** offers/preference→REPORT; known road→MEMORY/SPACE; coin→PROPERTY/ECO; relationship/custom→MEMORY/REL/CIVIC. Youth-choice law, guardianship and apprenticeship contracts are future civic/social owners; use this concrete authored local rule, never universal age-based authority.

### S176. A living changes after an injury

[Source](../../../features/npc-behavior/hardship.md#s176-a-living-changes-after-an-injury)

**C packet:** focal millwright, proud competent adult, injured left hand unable to lift heavy sections, mobile; trigger: hears stalled wheel while apprentice offers help. O: focal hears wheel's familiar fault sound now. M: repaired this fault before and knows the needed fitting. R: apprentice → millwright, can fit heavy sections and asks half the two-coin fee; customer confirms two coins for repair. I: earn through skilled work. **S delta:** Information refinement: millwright identifies a rhythmic knock previously caused by a loose upper fitting; sees apprentice lift a similar section unaided. Own left hand cannot grip that weight, right hand can mark parts. Same fee, injury and apprenticeship relationship; the suspected diagnosis still needs inspection rather than becoming fact.

**Actions C/S:** `inspect` → INSPECT(exposed wheel fitting); `mark` → USE(chalk,mark suspected fitting); `bench` → REST(workbench seat). S binds visible fitting and usable right hand; heavy lifting is a known blocker, absent from selectable immediate actions. Partnership/payment terms remain speech and prospective commitments.

**Hidden/next:** Acceptance and fault truth stay hidden. Default next: customer tells millwright and apprentice ‘Another worker has fixed it; I no longer need this repair,’ and both see wheel turning. Wheel rotation is the observed fact; repair success and attribution remain the customer's testimony. The customer's cancellation independently withdraws the job even if the fault persists. Remaining cooperation can be reconsidered without claiming focal completed work. **Producers:** sound→OBS; diagnosis→MEMORY/DEFINITION; injury→BODY; pay→REPORT/ECO; job→INTENT/WORK. Acoustic diagnosis and collaborative skill allocation are incomplete craft/CARE owners; competence does not guarantee correct diagnosis or unpaid authority over an apprentice.

### S198. A meal for the person who can leave

[Source](../../../features/npc-behavior/hardship.md#s198-a-meal-for-the-person-who-can-leave)

**C packet:** focal lodge resident, devoted adult, hungry but able to walk, uninjured; trigger: neighbor asks for last portion to seek relief. O: relative visibly weak beside hearth; one cooked portion owned by focal. R: neighbor → focal, relief cart due beyond pass at dusk and offers to carry word if fed; relative asks to eat now. M: footpath over pass known; cart road reported closed. I: support relative. **S delta:** Information refinement: relative directly says ‘I cannot manage the pass today’; focal recalls crossing it in half a day when well. Neighbor says cart is expected at dusk but has not seen it. Same last meal and affection; no prediction that feeding messenger guarantees arrival, or that visible weakness alone proves incapacity.

**Actions C/S:** `relative` → OFFER(meal,1,relative); `neighbor` → OFFER(meal,1,neighbor); `half-relative` → OFFER(meal,0.5,relative); `half-neighbor` → OFFER(meal,0.5,neighbor); `pass` → TRAVEL(relief-cart stop,known footpath). S identifies divisible portions; combinations cannot claim more than one portion. Meal divisibility is authored DEFINITION; native quantity discovery needs separate support.

**Hidden/next:** Cart timing and messenger's later choice stay hidden. Default supplied later encounter at stop: messenger sees no cart at dusk and hears a passerby say ‘It was delayed upriver.’ Lodge relatives receive none of this. Use actual chosen messenger only, or label a different messenger as a fresh seed; wait/return is another decision. **Producers:** weakness→BODY/OBS/CARE; schedule→REPORT/TIME; food→PROPERTY; affection→REL/INTENT. Relief logistics, fatigue and divisible meals require future TRAVEL/CARE/DEFINITION support; an empty response does not advance to dusk.
