# Player clarity UI verification

Branch `codex/player-clarity-ui` from `origin/main` `be68b1e0`, under the [player clarity plan](../projects/completed/player-clarity-ui.md). Evidence is manual browser and direct-request observation on a disposable world, not automated regression coverage.

**Environment (all sections unless noted):** macOS host, local PostgreSQL 14 disposable database `openlegend_playerclarity_20260928`, `OPEN_LEGEND_GOD_MODE=true`, `AI_BUDGET_USD=0`, no provider keys (no model calls possible), local loopback authentication, development server with Vite middleware (hot reload unavailable because another worktree held the HMR port; pages were reloaded manually). Browser: the Claude desktop browser pane at 1280×860 (desktop) and the 375×812 mobile preset. Paid provider cost: **$0**.

## E05 — searchable subject picker

**Setup:** 46 people spawned through the god person route within ~14 m of Mike, plus the bundled Ada, two hares, a deer and a bird. Time resumed briefly so the character's current sightings refreshed.

**Results:**

- The private mind panel (Character → My thoughts and relationships) now shows a searchable combo box. The first request returned 40 observer-labelled subjects plus a continuation; scrolling or pressing ArrowDown to the end loaded the remaining 9. Two pages had 49 unique subjects with no duplicates. The former first-40 cap would have hidden 9 of them.
- Labels were the character's own (“a person”, “a hare”) with status and distance (“In view · 7 m away”). Searching “Tester”, the spawned people's global name prefix, returned nothing.
- Keyboard only: typing a query, ArrowDown and Enter selected a person on the second page. Naming them “Tomas” and saving a note persisted; a later search for “tom” found “Tomas · has notes”, and reopening the panel loaded the saved name and note through the exact-subject lookup (the note editor previously looked only at the current notes page).
- Stale rows are cleared as soon as the query changes, so keyboard selection cannot pick a result from the previous query.
- Direct requests: another actor's ID on the owner route → 403; malformed cursor → 400 “Invalid people page. Search again.”; a cursor reused with a different query → 400 “People changed. Search again.”; the god route for an NPC returned its own observer-scoped subjects.
- God inspection of Ada rendered both pickers (note editor and authored feeling).
- Mobile preset: the list fit within the 375 px viewport (no horizontal page scroll); it opens above the field when there is no room below.
- Saving from a tab that had lost character control was refused with “Control changed. Choose Take control to continue.” (existing authority behavior).

**Limits of this evidence:** only one human account exists in local mode, so a second human's private mind was not requested through the god route (the route reuses the same `mayInspectPrivate` rule as `/api/god/mind`). The disabled “notes only” state for authored feelings needs an NPC that lost recognition of a noted person and was not exercised. Request latency was 44–131 ms with the world running at 1× and 49 visible people; no large-crowd measurement was made.

## R04 — merge targets beyond the page

**Setup:** fresh disposable world (the database was recreated after the E05 run). God mode added 60 small stones to Mike; 46 one-stone lots were split off through the inventory's own split actions (native `split-item` commands from a local setup client), giving 52 inventory lots: 40 on the first page and 12 on the second.

**Results:**

- A stone lot on the second page listed 40 matching lots with **Search more lots**, then 6 more on the next window: all 46 other stone lots, 35 of them on the first page, none repeated and not the lot itself. Before this change that lot could only offer the lots on its own page.
- Merging it into a first-page lot from the UI succeeded (“Possessions updated.”); stone lots went from 47 to 46 and one lot became × 2. The list now returns to its first page after any inventory command, because the command invalidates a later-page cursor.
- The equipped knife and a lot with a declared owner offered no merge targets, and the declared lot was excluded from other lots' targets (the old client filter compared only definitions and would have offered it, leaving the server to refuse).
- Refusals are now readable 400 responses instead of a generic 500: another character's inventory → “This container is unavailable.”; a normal page cursor reused for merge lookup → “Contents or access changed. Refresh this container.”
- Mobile preset: the merge select spans 17–358 px of the 375 px viewport with no horizontal page scroll; the native select, Merge and Search more controls are keyboard-reachable buttons.

**Limits:** containers with more than 200 children need several **Search more lots** presses; no large-container timing was measured. The browser pane was hidden during part of this run, so the world paused itself shortly after each resume (presence behavior); the merge was issued immediately after resuming.

## BW11 — very large piles

**Setup:** one ground pile near Mike built through the god item route: one stack of each of 11 base items plus woven bags (each bag is its own stack), first 261 stacks, then 1,001.

**Hover card:** with the pile centred, near the bottom edge and near the right edge, the card showed the pile name, the first 8 stacks and “+253 more · Look closer lists all 261” (later “+993 more … all 1001”). Near the bottom it flipped above the pointer (card 616–816 px in an 860 px viewport); near the right edge it flipped left of the pointer (985–1182 px of 1280). Before the change the card always opened below-right of the pointer with every stack, so it ran off the bottom of the screen. A flipped card initially rendered under the camera toolbar; it now renders above the HUD (it ignores the pointer and never coexists with the action menu).

**Complete lists:** keyboard only, focusing the pile's In view row and pressing Enter opened the detail listing all 1,001 stacks, with keyboard-reachable Pick Up All and per-stack pickup buttons. A context-menu event on the In view row opened the action menu, and **Pick Up ▸** opened the searchable list of 1,002 options (Pick Up All first). Shift+F10 from the browser tool did not produce a context-menu event, so the keyboard menu route itself was not exercised.

**Measurements (DOM commit time via a mutation observer; the browser pane was hidden, which throttles animation frames and timers, so paint timing was not usable):**

| Build       | Pile size | In view detail                     | Pick Up pullout open | Search keystroke                      |
| ----------- | --------- | ---------------------------------- | -------------------- | ------------------------------------- |
| Development | 1,001     | 158–288 ms (small entity: ~12 ms)  | 659 ms               | ~410 ms narrowing, ~394 ms clearing   |
| Production  | 1,001     | 130–187 ms (small entity: 9–13 ms) | 438 ms               | 109–157 ms narrowing, 268 ms clearing |

The state snapshot was 129 KB with the 261-stack pile and 327 KB with the 1,001-stack pile (the pile alone ~267 KB: every stack plus one pickup option each). God item creation into the pile slowed from ~69 ms to ~314 ms per item as it grew. Virtualization was not added; the measurements and trigger are recorded in [HV01](../limits/interface.md#hv01) and the large-pile benchmark item in [TODO](../maintainers/TODO.md#base-world-items--deferred-automated-validation).

**Short viewport:** at 1280×420 the Pick Up pullout was clamped to 396 px but its fixed 384 px list extended past the bottom of the viewport (list bottom 481 px). The popover is now a flex column and the list shrinks: list 87–407 px, popover 12–408 px.

**Limits:** host load from other work made early paint timings meaningless; only commit times are reported. Touch devices have no hover; they use In view and long-press/right-click as before.

## C11/E02 — older history and bounded search

**Setup:** same disposable world, run through a scratch in-process harness (not committed) that starts the real game server and issues native `say` commands for non-player characters, so other characters' speech could be produced without any model call. Ada spoke three lines near Mike (twice); a person 9 m away spoke two lines; a person 16 m away whispered “Meet me at zephyrwind hollow when the owls call” and said “The zephyrwind hollow hides quartzite tools”. Mike perceived the far lines only partly: “Meet […] at […] owls call” and “[…] hides quartzite tools”. Later filler lines (115 from Ada before she died of hunger, then about 2,000 from the 9 m speaker, paced after a tight loop hit the server's “busy” admission limit) pushed an earlier “obsidian needle” line more than 2,000 rows back in that speaker's own perspective.

**Speech search (`/api/world-events?type=speech&q=…`, UI and direct):**

- “moonflower” and the prefix pair “moon river” found both moonflower lines; “silver”, “flute”, “owls” and “quartzite” found their lines.
- **Privacy:** “zephyrwind” and “hollow”, spoken but never heard by Mike, returned nothing; “Farwhisper”, the hidden global name of a speaker Mike knows only as “a person”, returned nothing.
- Punctuation-only input → 400 “Search needs at least one letter or number.”; nine words → 400 with the word limit.
- **Continuation:** in the listener perspective holding 2,104 speech rows, the first “obsidian” search examined 2,000 rows in 184 ms, found nothing and returned `scanLimited` with a cursor; the next request found the needle in 29 ms. (Run directly against `readPerceivedEvents` in the harness because the player character had collapsed from hunger and stopped perceiving the flood.)
- UI: the World Events Speech filter search showed “1 match for “owls”” with the partly heard line, and “0 matches” for “zephyrwind”.

**Memory history (`/api/memories`, UI and direct):** Mike had 1,067 eligible memories; 54 pages returned all of them with no repeated ID. Searches matched only displayed memory text (“zephyrwind” none, “owls” the partial line, “moonflower” two). Another actor's ID on the owner route → 403; a malformed cursor → 400; a cursor reused with a different search → 400. In the Character panel the recent 20 extended to 24 and then 44 through **Older memories** (the first page overlaps the live snapshot and is deduplicated), and searching “moonflower” showed “2 memories matching “moonflower””. God inspection of a non-player character showed 20 memories in **Memory and thought history**; **Private thoughts only** showed an honest empty result (no model-produced thoughts exist in this world). Memory continuation measured 107 ms for a 2,000-row window without a match and 21 ms for the next request.

**Existing pagers:** Journal **Older entries** loaded 40 → 80 → 120 entries; Talk **Older messages** with the far speaker loaded 42 → 82 messages.

**Narrow width:** at 375 px the memory search form spans 13–338 px with no horizontal page scroll; the event search uses the same wrapping layout.

**Limits:** the browser pane was hidden during this stage, which throttles page timers; checks were driven through DOM events and mutation-free polling rather than screenshots. Scan timings are from one busy development host. Reflection thoughts (at most 100 retained) were not produced because no model runs; their existing full display was not re-exercised.

## Caption gap notice

**Setup:** the scratch harness produced native speech from Ada (revived by the god Revive action after she starved) while a headless Google Chrome instance (Playwright `channel: 'chrome'`, fresh temporary profile, 1280×860 and 375×812) viewed the game; the desktop browser pane was hidden and suspends rendering, which the caption overlay needs. Mike had collapsed from hunger and was restored with the **Recover at camp** action so he could hear again.

**Results:**

- A six-line burst from one identified speaker: three captions entered the per-speaker queue and the notice read “3 speech captions weren’t shown.” with **Read speech history** and a dismiss button.
- Keyboard: focusing **Read speech history** and pressing Enter opened World Events with the filter set to Speech and hid the notice; the dropped lines were listed there.
- **Dismiss** hid the notice and moved focus to the world canvas.
- **Reconnect gap:** with the browser offline, two lines were committed; after reconnecting, the reset snapshot's unseen lines (plus captions still queued when the reset cleared the overlay) raised the notice again (“6 speech captions weren’t shown.”) and no caption was replayed.
- **Hidden tab** (simulated by overriding `document.hidden` and dispatching `visibilitychange`, because headless background tabs stay visible): two lines spoken while hidden → “2 speech captions weren’t shown.”, no captions replayed on return.
- A six-line burst of the player's own speech showed a caption and raised no notice.
- **Narrow width:** first placed above the quick actions, the notice overlapped the camera toolbar; it now sits between the launcher rails below the time bar (76–299 px wide, 296–422 px down, toolbar starts at 656 px) with no horizontal page scroll, and captions are placed around it.

**Limits:** a real browser hidden tab defers the report until the tab is visible again (the report flushes from the render loop); the simulation above exercises the counting, not the browser's own throttling. Screen-reader announcement was checked only structurally (one persistent `role="status"` region with a fixed sentence); no assistive technology was run. Speech that leaves the 60-event live window before reaching the tab is only flagged as “possibly more”, and the flag's turnover detection was not provoked.

## BW17 — read-only promises

**Setup:** Mike's promises were spoken through native `say` commands issued by the scratch harness (the Talk composer only speaks natively to other humans; no model call exists in this world). Gathering used the native `gather` command on the camp's river stones at 8× speed. The Journal was viewed in headless Chrome.

**Results:**

- “I promise to gather stone”, “I promise to help you” (to Ada) and “I promise to gather 2 stones.” appeared as 3 of 16 open. Only the first read “Kept automatically when you gather Small stone.”; the other two read that the world does not check them automatically. Ada appeared as “a person” because Mike never learned her name.
- After gathering, the first became **Kept** with “You gathered Small stone.” and the game time; the count dropped to 2 of 16.
- Two rounds of 14 stone promises each kept by one gathering produced 29 kept promises: the Journal showed 2 open plus 20 past, and **Show earlier promises** (focused and pressed with Enter) loaded the remaining 9 with no repeats.
- Filling the open slots: of 15 further unsupported promises, 14 were recorded; the section read “16 of 16 open. New promises are not recorded until one is kept.” and the world held exactly 16 unresolved obligations.
- Overdue and cancelled (set through the existing raw `/api/commitment` amendment route, because the list deliberately offers no amendment) read “The deadline passed.” and “Cancelled. This does not mean anyone else agreed to release you.”; wording that implied a cancelled promise “stays open” was fixed during this check.
- The list was identical after a server restart (16 open, 29 past). A request body naming another actor was rejected (400); a past-page cursor from an earlier control session and a malformed cursor were refused with readable 400 messages.
- At 375 px the Journal had no horizontal page scroll; long promise text wraps.

**Limits:** only one human exists locally, so cross-account denial is by construction (no actor parameter) rather than a second-account request. Promises made by an NPC through model output were not produced.

### Promises on the stand-alone Rust server

November 22, 2026. The ordinary signed-in speech and gathering commands recorded three open promises. Gathering one stone changed the supported promise from open to kept and saved the exact gathering event as evidence. Unsupported wording stayed open. The narrow Chromium Journal showed the kept result and used the existing keyboard paging controls. The 29 kept promises appeared in pages of 20 and 9, with no repeats. Accented text, combining marks and an isolated UTF-16 code unit survived speech, the promise record and cold reopening.

The owner recovered the same promises after signing back in. A second player received an empty list for their own character. Requests to name another actor, use their cursor or reuse an invalidated tab were refused. Source and Rust independently served the same 29 kept promises, and Rust also opened the completed Source world through the existing current-format store.

A PostgreSQL lock held a promise read in progress. On the first Rust build it also blocked a new walk's receipt on the common reader. The new build used a request-owned history connection. The same walk was accepted and the new position was already visible while the query was held. Ordinary saving recorded it, and a cold open returned that position. In a separate held read, the creator withdrew an older promise before publication. The in-flight response withheld it, the old cursor expired, and fresh pages returned the 28 remaining kept promises. PostgreSQL removed the withdrawn source from the eligible index.

Native write and exact-text results use tree `44658e3135bd` and executable `94f58c44e5c2`. The held reads and browser use tree `fcf5d18b87f1` and executable `b8b98febf469`. Result hashes are `98b7b8af85e1` for the held walk and `6434c8f07b6e` for withdrawal. The Source run with the shared authored wording uses tree `9f2cd55adb48` and result `65c4f3bad97d`. The owner databases were disposable and the warm and cold Rust listeners released their reservations. All provider traffic was local and controlled. There is no throughput or model-quality claim.

At 16 open obligations, the seventeenth utterance was still saved once and survived replay and restart. It did not create another obligation. Disconnecting only the request-owned PostgreSQL connection during each history page returned a partial result with 20 then 9 kept promises. The regular receipt still returned, and a fresh history request reported a complete result. These checks use result `f52bc5efe073` on the same executable.

Rust loaded all 29 saved promise bodies into resident history in this world. These checks exercised indexed paging, held SQL, restart and live pending completions.

### Natural account retirement on the stand-alone Rust server

The listener checks installed account deadlines independently of player traffic and model calls. It prepares one due actor from their current resident accounts, uses the existing exact-cut reader for preserved source versions and queues the accepted changes in the ordinary save. A complete accepted collection can supply the Journal page before PostgreSQL catches up.

The Base world kept a promise after the player gathered a stone. An independently saved summary cited that exact promise. At the ordinary one-day deadline the live Rust server removed the promise from the Journal and the active search index. While the exact deletion waited in PostgreSQL, a fresh signed Journal request already withheld the retired promise and still showed a younger cancelled promise and two open ones. The same transaction preserved the retired body and its exact revision for the surviving summary. A cold reopen returned the same permitted page and preserved the archive.

Cancelling the blocked source-version read left the active row, index and signed page intact. The existing maintenance retry then retired that exact row and saved the same archive. An impression separately weakened at its installed deadline, keeping its record identity and occurrence provenance while PostgreSQL and cold reopening agreed on the new revision. The combined hourly and daily review, ordinary walk, save and cold read passed on the same executable. Locked server and addon checks, new-file formatting and the network boundary check passed.

The signed Journal qualifies expiry and planned retirement. Serving a still-eligible body omitted by a partial install remains separate. Above six game hours, the existing Source startup selection omitted the old resolved promise while PostgreSQL retained it and supplied both open promises. Ordinary stand-alone startup loads complete current accounts, and its signed Journal still showed the old kept result at that age. The partial-load reader retains its exact saved-body validation.

Tree `7e700e63d8e8`, patch `7dbc0e7b75bd` and executable `461a14c81ad6` identify the tested code. Results under `nsc04-live-account-retention-20261122` include held save `2759c0fabdd3`, cancelled read `24678c003405`, impression `4f5fcdbf1e70` and combined review `2e496bafec42`. The first prolonged run stopped because PostgreSQL ran out of local disk. An earlier broad lock timed out the clock write, and an older review release lacked current Trade data. The focused results used separate disposable databases and released their native reservations. Controlled provider cost was $0.

### Revisioned promise amendments on the stand-alone Rust server

November 22, 2026. Through the existing authenticated `/api/commitment` caller, Source and Rust accepted unilateral cancellation, a deadline and a changed completion rule. The deadline became overdue during ordinary play. The newly tracked promise was kept by actual gathering and saved with the exact occurrence as evidence. Cancellation retained the original words and speech evidence. A replay at the old revision, a retired occurrence type, a foreign target, an uninstalled item and a second account without control were refused. Cold reopening returned the same open and past records.

During another run, speech and immediate cancellation entered the same ordinary save. PostgreSQL placed the promise once with cancellation at revision two. Cold reopening showed the original words and the final status. The result hash is `3a2551535cde`. An earlier test held a save past its SQL timeout and did not verify this case.

The Source reference `54fab59460b0` and Rust candidate used separate disposable PostgreSQL databases. The Rust pin was tree `99b6d43ce5db` and executable `180bef3a6eb0`. Type checking, the locked Rust build and the network guard passed. There are no new browser controls, provider charges or speed claims.

## Reaction bubbles

**Precondition checked:** accepted gestures already exist as committed `expression` events (seven fixed verbs admitted by `commitActorResponse`, no mechanical effects) and reach a viewer only through that viewer's perceived-event projection. The overlay therefore proceeded (the tracker's “record the gap and stop” branch did not apply).

**Setup:** the scratch harness committed Ada's gesture responses through the real `commitActorResponse` admission path inside a normal service transition (no model call); headless Chrome watched at 1280×860.

**Results:**

- Ada waving toward Mike showed an italic “Waves toward you” above Ada for about 4 s; the polite live region read “a person Waves toward you” (Mike does not know Ada's name).
- Ada nodding toward a newly spawned person Mike had never named showed “Nods toward a person”. The same gesture in World Events read “a person nods toward Quillon.”, exposing a name Mike never learned; this pre-existing disclosure is recorded in [TODO](../maintainers/TODO.md#future-character-reaction-bubbles).
- A gesture toward a person Ada could not see was refused by admission and produced nothing.
- After expiry no notice remained; reloading the page did not replay old gestures.

**Limits:** no model produced gestures (live cognition is unconfigured); overlap with simultaneous speech captions and work bars, narrow-width edge clipping and assistive-technology output were not qualified. Notices use the overlay's existing wall-clock lifetime and have no on/off preference.

## Review follow-up

**Review:** a five-part review of the whole branch (privacy and authority, server correctness and performance, client correctness, accessibility and layout, documentation), with a second reviewer trying to refute each finding. Confirmed findings were fixed and rechecked on the same disposable world after a server restart, through direct requests and headless Chrome (1280×860, 375×812 and 340×740). One reported race, a promise listed twice or not at all while a tick lands mid-read, cannot occur: the HTTP dispatcher holds the mutation lane for the whole promise read. A defensive duplicate filter was still added.

**Server results:**

- **Search no longer depends on the database locale.** Words are now matched in JavaScript after normalization, instead of by PostgreSQL's parser, which under this database's C locale glued non-ASCII punctuation to words and did not lowercase accented capitals. A nearby character said “Wait—Burst the dam, Éloise…really?”. The player had collapsed from hunger and was out of earshot, so the check read Ada's perceived events through the same server function and Ada's memories through `/api/god/memories`. `burst`, `burst dam`, `éloise`, `ÉLOISE`, `really` and `wait` all found the line. `eloise` without the accent did not, as documented. The player's earlier searches (`burst`, `owls`, `moonflower`) still matched; `zephyrwind` (unheard) and `quillon` (a name never heard) found nothing.
- **Search continuation works for long searches.** Cursors now carry a digest of the search words instead of the words themselves. With a 160-character authority scope a continuation cursor measured 464 characters whatever the search length. Reusing it for a different search was refused (“This event page expired. Refresh the event log.”). Before this fix, ordinary 6–8-word searches produced cursors longer than the 2,048-character limit, so **Search older events** failed.
- **The private-thoughts filter is bounded.** For the player (2,008 retained memories, no private thoughts) the first request examined its 2,000-row window in 38 ms and offered continuation; the continuation finished in 10 ms. Before this fix the filter could walk the whole history in one request. Plain paging still returned all 2,008 memories exactly once.
- **Promise count matches admission.** The Journal read “15 of 16 open.” with the server's admission count equal to the listed open promises.

**Client results:**

- **Memory history:** the first **Older memories** press now replaces the live snapshot with two history pages (20 → 40 rows), and three presses gave 80 rows with no React duplicate-key warnings. Before, same-time memories could repeat after the second press. Keyboard focus stays on the button while it loads, because busy load buttons now use React Aria's pending state instead of being disabled.
- **Notes:** after saving a person's notes, “Knowledge updated.” and the saved text stay on screen while the notes reload. Searching the picker for `zzzz` shows “No one this character knows matches “zzzz”.”
- **Missed-caption notice:** World Events was open with a search for `owls`. Three lines were missed while the tab was hidden, and the notice read “3 speech captions weren’t shown.” Activating **Read speech history** with the keyboard cleared the search, chose Speech, moved focus to the event-type filter and settled the notice. Closing and reopening World Events showed All again, as before this branch. After another miss, turning captions off hid the notice, and turning them back on did not bring the old count back.
- **Narrow layouts:** at 375×812 without a panel the notice sits between the launcher rails at (76, 296)–(299, 422). With the Journal sheet open it moves over the sheet's header at (12, 373)–(363, 453), below the open-panel tabs (325–365), so the tabs stay usable; the sheet's own title and close button are covered until the notice is opened or dismissed. At 340×740, where the rails become a row, it sits below the launcher row at (12, 342)–(328, 422), or below the tabs at (12, 390)–(328, 470) with a sheet open. In every case **Read speech history** was hit-testable and there was no horizontal scroll.
- **Merge targets:** pressing **Search more lots** with the keyboard keeps focus on the button while the next window loads, instead of dropping it to the page. When the last window loads the button is removed and focus returns to the page. **Show earlier promises** behaves the same on its last page.

**Second focused review:** a review of the fix commit alone confirmed 11 smaller issues, all fixed and rechecked:

- Speech search now reads its matches, and the bodies loaded for them, in one read snapshot. A match whose row vanished mid-read now gives “History changed while loading. Refresh the event log.” instead of a generic invalid-input error.
- A window that ends exactly at the oldest row no longer offers an empty “search older” step. With a stub reader, 1,999 and 2,000 remaining rows reported no continuation and 2,001 did.
- “izmir” and “İZMİR” find “İzmir” (lowercasing İ adds a combining dot that is now folded). Speech and memory searches, one-row paging and the promise count were rechecked through the routes after the change.
- The notes editor is no longer remounted by a save when the private mind has several pages. On Quillon's mind, paged by 25 creator-authored feelings, saving notes about a chosen subject kept the choice, the “Knowledge updated.” message and the editor. Editing now waits for the refreshed revisions after a save, and a successful retry clears the old load error.
- Memory history: **New memories — refresh** cancels a page still loading, a memory arriving during the first load now offers the refresh, and clearing a search while it loads no longer leaves the panel busy.
- With a sheet open on narrow screens the notice no longer covers the open-panel tabs (see above).
- The Promises list no longer says “You have not made a promise yet.” while unlisted commitments count, and it explains when those fill the limit.

**Documentation:** corrected claims that corrected memories are hidden (they stay visible as witnessed history), that search can never reveal hidden names (it adds nothing beyond displayed text, which still has the tracked gesture-name leak), that subject pages never repeat, the promise count rule, World Events filter ownership and the promise design's method name. Two MH05 links that had been pointed at MH08 were restored, and deferred automated coverage is tracked in the [TODO](../maintainers/TODO.md#player-clarity--deferred-automated-validation).

**Limits:** no automated tests. Search timings come from one host and one small world. Assistive-technology output was not checked.

## PG03 — Action discovery and commitments — October 3, 2026

**Scope/environment for this section:** `codex/pg03-action-clarity` from refreshed `origin/main` `c4e18d91`, with local checkpoints and the final PG03 diff. macOS, installed pinned dependencies, production Vite client, real HTTP/state stream and disposable loopback PostgreSQL fixtures; Chromium headless with software rendering. The server used `tick: false` so native game-time advancement was deliberate. Fixture setup resumed the native clock when entry/presence left it paused. No application save was reset. The earlier sections’ God-mode/browser setup does not apply here. Additional Jev/provider cost: **$0**; cumulative task total: **$0**, with no model requests.

### Ordinary journey

A supplied `base:swing` fixture recipe named Review sling was admitted, supplied materials were placed through the immutable native fixture owner, and the sling was actually manufactured by native craft work. Its declared profile was 60 game seconds, damage 18, range 7 m and base accuracy 0.9. This is an explicit known fixture, not evidence of live invention, model quality or novelty.

- The actual inventory compared the manufactured sling with the exact equipped knife using matching native characteristics, including range. **Explore uses and targets** opened the existing action picker for that exact sling.
- The hare choice identified its target/tool and showed one-projectile consumption and game-time duration on the row. Persistent details, opened with keyboard Space, included distance, health, approach with unknown route length, ammunition, equipment behavior and uncertain outcome. A refresh retained search, opening order and expansion; closing returned focus to the inventory opener.
- The actual browser command named the selected sling and hare. Native advancement consumed one projectile; the hare’s health remained 18 → 18 in this specimen, and the equipped knife stayed equipped. An advertised chance therefore did not become a promised hit or kill.
- The full catalogue found the known craft recipe and choices on other perceived targets. No-match produced an explicit message. Gathering selected the exact reeds; **Stop current work** used the existing native cancellation and left no active action.
- **Make a freeform request** opened the existing character-action composer with its unsent text intact and dispatched no interpreted request. A blank inventory quantity draft survived browsing and viewport changes. Configuring shortcut 1 to Equip Review sling and pressing 1 submitted that same exact item identity; the saved three pin slots remained intact.
- A fresh native catalogue explained missing crafting knowledge with a learn/invent remedy. In a controlled native variation, a recipe known only to another actor stayed absent from the player’s complete catalogue.

### Stale, failure and layout evidence

The same ad-hoc browser probe exercised ordinary cases and then a focused remaining-case segment; unchanged ordinary evidence was reused after specific corrections.

- A held initial read displayed **Loading actions** without a false empty result. A held refresh displayed **Checking current choices**; Enter sent no command. Switching to the full catalogue cancelled/fenced the older contextual read, whose delayed completion could not replace the new scope.
- Aborting an action read produced an explicit failure, removed prior commands/details and retained search. A deliberate Refresh recovered. A disclosed empty-response fixture showed genuinely empty permitted discovery separately from failure and no-match, even with **Look closer** present.
- Actual native unequip/drop moved the selected sling out of custody. The inventory revision invalidated its prior details, the server returned **This possession is unavailable**, and no alternative tool replaced it. The expected-loss HTTP message is deliberately safe for foreign/nonexistent selections too; unknown exceptions remain generic.
- A fixture spatial transition moved the selected reeds outside perception. The current menu immediately removed facts/commands, retained search and explained target loss; Enter did nothing. The complete catalogue also omitted those reeds.
- A real native control replacement removed the action menu and private details and exposed the existing **Game Paused** boundary. No old read repopulated it.
- Changing native pause/resume availability with unavailable choices disclosed retained the exact row order, expanded detail and keyboard focus. Rows stayed mounted but commands were unavailable while being checked.
- Actual screenshots were visually inspected at 1440×900 desktop, 320×600 narrow and 1024×400 short sizes. At 320×600, a scoped text override doubled menu/input/row/utility/detail text to 28 px/40 px. Search and fixed controls remained within the viewport, reasons/names wrapped, and the result region retained more than 80 px of scrollable height. This is enlarged menu text, not browser zoom or a whole-interface accessibility pass.

Corrections demonstrated by the probe: persistent unavailable reasons also appear in the supplementary tooltip; long details no longer leave refresh/close beneath the clock; wrapped utility text grows rather than overlapping; inspection no longer suppresses the empty-catalogue message; expected custody/target loss has a specific safe HTTP explanation; pause-only rechecks retain mounted rows and focus. Setup selector/route-hook mistakes were repaired in the temporary probe, not treated as product defects.

### Selected checks and limits

TypeScript and the production build passed. Six existing native checks in `apps/client/src/action-browser.test.ts` and `apps/server/src/action-catalogue.test.ts` passed with `AI_BUDGET_USD=0`. Changed-file formatting and added/updated relative documentation links passed review. The existing `tests/browser/actions.spec.ts` regression passed: one test in 51.9 seconds, including scoped search, material/time tooltip, keyboard inspection/blocked activation, saved unavailable preference through reload and empty-ground movement scope. Its final run used the temporary 30-second expectation/120-second run allowance. Completed ad-hoc segments ended with no browser exceptions or paid requests and closed their owned servers, browsers and disposable databases.

The stock browser expectation/60-second run allowance timed out during slow software-rendered entry/reload. A temporary local configuration lengthened the expectation/run allowance; repository CI settings and assertions were retained. These observations establish the selected scripted native/client journey, not uncoached player comprehension, physical-device performance, large catalogues/population capacity, live provider quality, native IME, WebKit/Firefox, assistive-device use or full accessibility. PG04 retains preview efficiency; AC11/UIUX and DG01/ND13/ND18 retain their broader programs.

### Requested review follow-up — October 4, 2026

The requested thorough review uses completed PG03 `539b4cf9` as its comparison baseline. The macOS arm64 host reports Apple M1 Pro, 10 logical CPUs, 32 GiB memory and Node 22.23.2; browser rendering is Chromium/SwiftShader, not physical GPU qualification. Review checkpoints `de00aaf4` and `42afa597` contain the functional corrections; final documentation records their actual evidence. The branch remains `codex/pg03-action-clarity` in `/Users/mzw/.codex/worktrees/f307/OpenLegend`. Refreshed/reconciled `origin/main` remains `c4e18d91848b5b6d367dda1d7214a9f8222cf070`; the rebase was already up to date. No task-to-task communication, provider request, paid retry, main-checkout edit or shared-history rewrite occurred. Additional and cumulative provider/Jev spending for PG03 remains **$0**.

#### Correctness and native comparison

A temporary native probe used actual `WorldService`/catalogue/native admission with an owned disposable PostgreSQL fixture, 111 possessions and 138 entities: 24 same-named ranged tools, 80 fuel lots and 30 projectiles among ordinary world content. The catalogue read left serialized world state, randomness and effects unchanged.

- Before review, selecting a Wood lot in an owned bag that denied access returned Split and item facts. The corrected read refuses it as **This possession is unavailable** before returning choices/details. A separate accessible-bag variation discovers the nested lot's exact offer/fuel choices. This repairs projection access without changing native mechanical eligibility.
- The original compact offer cutoff and per-definition fuel grouping omitted later exact lots from full discovery. The final full fixture returns 1,405 choices, compared with the baseline's 395. Every previous serialized action ID, command, fact, enabled status and reason remains identical; added choices are exact offer/fuel uses. Later fuel lot 79 and tool 23 are present, and selected fuel lot 79's uses bind only that exact item. Compact/NPC consumers retain their existing defaults.
- Request-scoped definition/target/item/recipe and tool-name/projectile maps replace repeated candidate lookups. Tools and compatible ammunition are prepared once before target expansion. The original and corrected native command/preview owners remain unchanged; no retained authorization or preview cache is introduced.

Sequential native timing specimens before the complete-lot correction provide a matched 395-choice comparison: baseline warm full reads 245.2–261.3 ms, indexed reads 199.9–224.3 ms; exact hare reads with 38 choices fell from 14.38–15.05 ms to 7.84–9.60 ms. After complete discovery adds formerly missing offer/fuel choices, sequential full reads of 1,405 choices take 296.3–325.6 ms warm (350.6 ms cold); the selected-tool result now has 10 choices and takes 3.3–3.7 ms warm. A final run concurrent with browser/tests takes 385.7–413.5 ms for the full result and 12.6–17 ms for the hare. These specimens establish preserved output and reduced repeated lookup work, not a universal speed ratio or latency/capacity acceptance; the full before/after choice counts differ materially.

#### Actual client journey and display work

A temporary production-browser probe used real HTTP/state-stream/native commands, a controlled server without automatic ticks, disposable PostgreSQL, headless Chromium/SwiftShader and 24 knives plus 80 fuel lots. This different tool profile exposes 1,443 complete choices. The fire was explicitly set to about one hour of fuel so an additional piece was admissible; the default full fire correctly refused fuel before that fixture adjustment.

- The full menu initially mounts 40 command rows, with zero collapsed detail fact bodies. Keyboard **Show more choices** mounts 80 and focuses the first newly added exact command; explicit Refresh keeps 80. Search still covers the complete permitted result.
- Searching visible identity **add item 79** finds the later fuel lot beyond the initial display. Keyboard Space opens its persistent details. Pause/resume preserves the same expanded row and focused summary while availability changes. At 320×600, query and summary focus remain, names/reasons wrap and controls remain reachable; the actual narrow screenshot was visually inspected.
- Final source review keys catalogue/search filtering by visible target identity rather than position-only entity patches. An actual small native reeds movement retains its expanded detail and summary focus. Moving those reeds outside perception removes their exact row without dispatch; restoring native placement restores the permitted row. Current entity data still updates subject/icon presentation.
- The browser submits the exact native fuel command for `review-fuel-79`. After its actual HTTP acceptance, native progress consumes one from that lot; the first same-named lot remains unchanged. Searching **offer item 79** finds the exact later recipient offer, including its current readable unavailable explanation.
- An aborted read removes prior commands and retains search; explicit Refresh recovers the exact choice. Completed probes recorded no browser exceptions or paid requests and closed their owned browser/server/database lifecycle.

Before display windowing, two software-host specimens mounted all 1,443 rows: opening to ready took roughly 3.2 and 2.5 seconds, with no-match feedback roughly 0.5 seconds and 69 ms. The final concurrent browser/native/test run takes about 6.2 seconds to ready and 0.5 seconds for no-match. A final separate run after the position-filter correction takes about 1.4 seconds to ready and 0.6 seconds for no-match. Host contention, Playwright observation overhead and different run conditions prevent an end-to-end speed claim. The verified improvement is bounded initial DOM work and deferred collapsed detail bodies while preserving complete discovery. Full result generation/transfer/filtering and deliberately showing every row still grow with permitted combinations. [AP01](../limits/interface.md#ap01--ordinary-action-discovery) and [PF05/PG04](../maintainers/performance.md#pf05--public-view-and-browser-responsiveness) retain complete-path attribution, larger-content/load and physical-device qualification.

#### Selected regression checks and limits

After the final position-filter correction, TypeScript and the production build pass again, and the production-browser probe passes including native visibility loss/reentry, focus, exact fuel use and failed-read recovery. Eight existing checks across `apps/client/src/action-browser.test.ts`, `apps/server/src/action-catalogue.test.ts` and `apps/server/src/design-system-view.test.ts` pass with `AI_BUDGET_USD=0`. The existing `tests/browser/actions.spec.ts` also passes: one test, 52.3 seconds, using the same temporary 30-second expectation/120-second run allowance described above. The existing checks’ unaffected scope is reused after the final position-filter correction; its changed behavior is exercised through the real production-browser probe. Repository assertions and CI timing are unchanged. The build retains existing PlayCanvas `worker_threads` and chunk-size warnings.

The full affected diff was inspected and corrected. Pinned formatting passes for changed current source/documentation, and all 54 added/updated relative links resolve to existing paths/headings. The historical implementation-status addition was reviewed in place without reformatting its unrelated baseline tables. The temporary follow-up probe initially used obsolete direct position access; it was corrected to the existing native spatial helper. A subsequent probe assumption expected a full-catalogue no-match Enter to retain the menu, but its existing contract deliberately opens an invention draft; the visibility check was corrected without changing that product behavior. Completed corrected probes passed and cleaned their owned lifecycle. No new permanent automated tests or full unrelated suite were added. Prior ordinary comparison/shot/cancellation/pin/draft and stale target/control/layout evidence remains applicable where behavior is unchanged. Uncoached comprehension, physical-device/large-world performance, complete accessibility/assistive input, native IME, Firefox/WebKit, remapping and broader first-encounter narration remain open. PG03 is implemented and reviewed; this scoped delivery does not close AC11/UIUX or the full DG01/ND13/ND18 programs.

### Second requested review — October 4, 2026

Reviewed the full PG03 branch against refreshed `origin/main` `c4e18d91848b5b6d367dda1d7214a9f8222cf070`; the existing branch `codex/pg03-action-clarity` was already up to date. This pass starts at `88d96702` and keeps the same worktree and native/browser environment described above. No task communication, main-checkout edits, paid calls or shared-history changes occurred. Additional and cumulative provider/Jev cost: **$0**.

Two reproduced presentation defects were fixed. Inventory's **Cook one** shortcut omitted the fire while its preview could choose a world fire; full and selected-item discovery also imported that ambiguous choice alongside exact-fire choices. Inventory now uses **Explore uses and targets**, and all discovered executable cooking choices name both meat and perceived fire. A selected meat item with no visible fire retains an unavailable cooking choice with a remedy. A one-fiber lot formerly blocked preparation even when another carried lot supplied the second fiber. Inventory now reuses the domain carried-total query, and player-only details explain cross-lot supply selection. Native command/admission and NPC facts remain unchanged. Selected-item candidate generation skips unrelated possessions.

A disposable PostgreSQL/native scenario checked two fires, two meat lots and two one-fiber lots. Catalogue reads preserved the serialized world. A chosen fire going cold made its exact cooking choice unavailable; submitting the earlier command was refused without selecting the other lit fire or consuming meat. After relighting, the same command started at that fire and produced cooked meat, consuming one from the selected lot while leaving the other meat lot unchanged. Preparation was available from the selected one-fiber lot and actual completion consumed both; a later single-fiber supply was blocked. Moving both fires outside perception removed executable cooking and returned the explicit missing-fire remedy.

The production-browser scenario followed inventory → exact-fire choices → keyboard-opened commitment details → actual cooking command and output. It verified no ambiguous **Cook one** button, both fire choices, the chosen fire in the submitted command, missing-fire guidance after explicit Refresh, retained search and recovery after restoring perception. Returning through **Back to contents** selected a one-fiber lot; both its direct preparation button and catalogue choice were enabled, longer detail explained cross-lot materials, and actual browser execution consumed both lots. A 320×600 screenshot was visually inspected: the focused disclosure, wrapping text, scrolling detail region and fixed utility routes remained usable. The completed run recorded no browser exceptions or paid requests and closed its browser/server/database. Two earlier probe assumptions were corrected: visibility changes suppress lost targets immediately but new catalogue guidance needs the existing Refresh route; compact inventory needs **Back to contents** before selecting another item. These were probe corrections, not new product behavior.

A separate bounded native growth check used 111 possessions / 138 entities, including 24 same-named ranged tools, 80 single-fiber lots and 30 projectiles. It returned 845 complete choices in 277 ms cold and 213–239 ms on four subsequent reads. Selected-tool discovery returned 10 choices in 4.6 ms cold and 3.6–3.8 ms subsequently; serialized world state remained unchanged and inaccessible selected contents were refused. This material-heavy workload differs from the prior fuel-heavy specimen, so it does not establish a before/after speedup or large-world capacity. Full projection still repeats item detail/comparison and carried-material reads; [PF05](../maintainers/performance.md#pf05--public-view-and-browser-responsiveness) retains their attribution and shared-read follow-up alongside PG04 preview work.

Eight focused existing checks across action-browser, action-catalogue and design-system-view passed (three files, 7.33 seconds), as did TypeScript and the production build. Existing PlayCanvas externalization/chunk warnings remain. Final changed-file formatting, all 60 added/updated relative links and anchors, and diff checks passed. No new permanent tests or broad suite were added. Earlier stock browser, stale/failed-read, tool/pin/draft and broader layout evidence is reused where unchanged. Remapping, broader first-encounter narration, uncoached comprehension, full accessibility/assistive-input, IME, Firefox/WebKit and physical-device/large-world performance remain open under their existing owners.

## Remove duplicate action details — October 14, 2026

The owner removed the separate touch/keyboard action-detail requirement. An isolated Vite preview rendered the actual action-row, panel-action and prepared-attack components in the Codex in-app browser, using example data and local command callbacks rather than a game server. All three had zero detail accordions. The action explanation retained description, time, yield and unavailable reason; panel-action and prepared-attack text remained on their row/heading hover titles. An available row, panel action and Release shot each invoked their callback once; activating the unavailable row invoked none. A screenshot was inspected and retained outside the repository.

Typecheck, the production TypeScript gate, a production Vite build into a temporary directory, changed-file formatting and full affected-diff review passed. The preview and build left the existing game server and its served build alone. This is component interaction evidence, not a fresh full-game command, persistence or assistive-device qualification. No new permanent tests, model calls or real save changes were made. The temporary preview's initial dependency alias was corrected before verification.

## Right-click category submenus — October 14, 2026

Mike replaced action-category accordions with counted submenus that open to the right. This supersedes the category presentation in the earlier same-day [first-opening evidence](command-frame-spikes.md#first-opening-action-menus-and-sections--october-14-2026); its server measurements remain valid historical evidence. [Ordinary discovery](../action-experience.md#ordinary-player-action-discovery) and [AP01](../limits/interface.md#ap01--ordinary-action-discovery) own the current contract.

An isolated Vite preview mounted the actual ActionPicker, ActionChoice and shared creation picker against a fixed local action-response fixture (46 Gather choices, including one unavailable choice, plus Travel). It did not use the running game, saved worlds, providers or real game commands. Callback observations establish UI selection only.

- Closed categories mount zero action rows. Opening Gather shows its choices to the right, initially 40; Show more reaches all 46 and focuses the first added action. Closing and reopening retains the reading window. After a possession-revision refresh, reopening still shows the retained window.
- Right opens the submenu; Down enters its first row and Up from its heading reaches the last control. Left restores focus to the category. Escape closes the submenu while leaving the parent picker open. Selecting an available action invokes one preview callback. The unavailable row remains keyboard reachable, displays its reason and invokes no callback on Enter.
- Search shows matching action rows directly, including choices outside the previous 40-row window, and Enter invokes a displayed available choice. It uses the existing full-result filter rather than searching only mounted rows.
- At a 1280×720 viewport, the submenu opens right in ordinary placement and flips left near the right edge. Its bounds stay within the viewport. A separate 420×320 iframe exposes the case where neither side fits; the shared popup now overlaps its parent and remains within the 12px viewport insets, with a 254px scrolling body in that fixture.
- A 420×600 iframe with actual 28px action-button text (versus the normal 14px) keeps the popup within bounds. A long action label wraps without horizontal overflow and remains selectable after Show more. Screenshots were visually inspected.
- The shared Add something → Items picker still opens a second submenu, filters its leaf choices and invokes the selected Stone callback once, closing both creation popups.

The fit correction observes only an open popup’s positioning/size changes and disconnects on close; it adds no world scans, polling or server requests. Existing memoized full-catalogue search/grouping remains proportional to the permitted catalogue. This is behavior/geometry evidence, not a new device-latency or large-world performance qualification.

TypeScript checking, production TypeScript checking and a production Vite client build to a private temporary output directory pass. The normal served build was preserved. Existing PlayCanvas worker externalization and bundle-size warnings remain. Changed-file formatting and diff review are included. No permanent automated tests or broad test suites were added/run; full-game server admission, other browser engines and assistive-technology acceptance are outside this isolated UI evidence. All preview tabs and the owned preview server are closed after checking.

## Shared scrollbar appearance — October 14, 2026

The prior isolated submenu screenshot supplied Gather fixture rows under an empty-ground heading to exercise scrolling. It did not show actual empty-ground discovery. Source inspection confirms that ordinary empty-ground selection sends a position without a target, and the server excludes resource actions in that scope; current empty-ground choices are movement and the installed evasion step. No action-discovery behavior changed for this scrollbar repair.

Scrollbar appearance now has one owner in the design-system base stylesheet, applied automatically to game UI roots and descendants, including portaled submenus. Repeated select, panel and inventory rules were removed. Containers retain their existing sizes, overflow, native scrolling and intentional hidden-scrollbar tab treatment.

An isolated browser preview of the actual action picker and a panel-body scroll region shows the same thin muted thumb and transparent track in both. Computed scrollbar colors match; screenshots were visually inspected. Wheel input advances the submenu, and End/Home keyboard input scrolls the panel. The corrected fixture labels the selected reed patch and returns only its movement example for empty ground. These are UI fixtures and source-trace evidence, not real game-command outcomes or a full live-game qualification. The production Vite client build to a private temporary output directory, changed-file formatting and diff review pass. Existing build warnings remain; no game server, saves, providers or broad test suites were used. Owned preview tabs and server are closed after checking.

## Contextual menu scope and small groups — October 14, 2026

The owner’s latest correction supersedes the earlier all-sizes submenu rule. Categories of one or two choices render directly; larger groups retain right-opening submenus. Right-click presents currently available contextual choices, without walking, unavailable-action, complete-catalogue or freeform controls. Walking rows, including the unavailable missing-destination placeholder, are omitted from explicit browsers too; primary-click walking remains unchanged. Settings & help launches the separate known-action browser. Inventory’s explicit Explore uses and targets retains its item scope, saved unavailable-action preference and explanations; an inventory right-click remains contextual. No server, protocol, native admission or world rules changed.

The actual ActionPicker and shared creation picker were mounted in an isolated browser preview with explicit sample data. Observations:

- A resource response containing two available Gather choices, a blocked Gather choice and a move command renders the two available actions directly. There is no category drawer, Walk here, unavailable-action toggle, complete-browser entry or freeform footer. Selecting an action invokes one preview callback. Searching for the blocked choice reports no matching available actions and Enter invokes nothing.
- An empty-ground response with move and evade commands shows only Evade here directly, with no drawer. A larger resource group shows a submenu with 45 available choices; it mounts 40 initially and Show more reaches 45 while focusing its first added command.
- A separately launched complete browser retains its unavailable-action control, blocked-choice reason and freeform route, while excluding both an offered move command and the unavailable move placeholder. Its caption explains that it concerns currently visible/carryable things. The explicit item-use browser also retains the blocked-choice reason. These are browser-mode UI checks; the Settings & help launch wiring was reviewed in source and compiled, without operating the parent’s running game.
- The creation picker’s two-option group renders direct buttons, retains visible God mode labels and invokes its selected callback once.

The response fixture initially mislabeled a stop command as Walk here; it was corrected to a real move intention before qualification. Fixture callbacks demonstrate UI dispatch only, not native game outcomes. No browser/server state from the running game, saved worlds, providers or paid routes was used. The new filter is prepared once per changed catalogue or browsing mode, then reused across search edits; costs still grow with the complete permitted catalogue and the number of inline small categories. The 40-choice window bounds a larger category/search, not every inline row in the whole menu. No scale or latency improvement is claimed.

Typechecking, production TypeScript checking, a production Vite client build to a private temporary directory, changed-file formatting and scoped diff review pass. Existing PlayCanvas externalization/bundle-size warnings remain. Owned preview tabs and server are closed after checking; full-game, other-browser and assistive-technology qualification remain outside this isolated evidence.

## Known unavailable actions and hover explanations — October 15, 2026

Mike clarified that All actions must retain actions the character knows when current prerequisites prevent execution. The quick suggestions remain executable choices; the complete contextual/category/search lists and explicit browsers include known unavailable choices without a visibility toggle. The previous stored preference no longer filters these lists. Dimmed labels and desaturated icons distinguish blocked rows. Their existing hover/keyboard explanation retains the description, blocking reason and permitted facts, while the existing press guard rejects execution. Server knowledge/disclosure and actual action admission are unchanged: catalogue crafting still uses the actor’s known recipes, and learning entries use inspected permitted records. No client-side knowledge grant or hidden-definition enumeration was added.

An isolated preview mounted the actual menu with a response fixture containing available and unavailable actions and the old visibility preference set to false. The resource’s quick suggestions contain only its two available Gather examples, while All actions counts all three known choices and shows the unavailable row dimmed. Mouse hover and keyboard focus both expose its description, reason and time fact. Native click and Enter invoke no preview command. The separate complete browser also includes the blocked choice without a toggle and finds it through search. Screenshots were visually inspected; these are interaction fixtures, not native gameplay/knowledge qualification.

A larger category initially mounts 40 of 46 known rows. Native scrolling, without pressing Show more, mounts the remaining six, including the unavailable final row. Lists reveal another 40 rows when scrolled within 80 CSS pixels of the end; duplicate events before rendering reveal only one window. Automatic reveal preserves focus, while the explicit Show more button retains its keyboard focus-to-new-row behavior. The operation adds no request, world scan or poll. Its cost grows with rows actually revealed and retained category windows; the quick shortlist stops once its small allowance is filled and is reused across unchanged catalogue/query inputs. No latency or large-world capacity claim is made.

Typechecking, production TypeScript checking, a production Vite client build to a private temporary directory, changed-file formatting and scoped review pass. Existing PlayCanvas externalization and bundle-size warnings remain. No saved world, live game server, provider or broad test suite was used. Preview tabs and the owned server are closed after checking. Other browser engines, assistive technology and complete live-game qualification remain outside this isolated evidence.

## Empty and unavailable action categories — October 15, 2026

The server catalogue supplies permitted category labels separately from actual choices. Generic family fallbacks, a missing walking destination, Stop with nothing to stop, and unspecified teaching no longer produce leaf rows. Concrete known preparations missing ingredients/heat and casting missing its required tool remain explained choices. Existing installed-support, selected-target, possession and character-knowledge filters are preserved.

A no-cost, disposable starting-world probe invoked the real catalogue producer and grouping helper using actual observation, with authority/availability deliberately refused by a small service fixture. It returned 450 concrete catalogue choices, retained all three character-known crafts, exposed Equipment and Body as empty category labels, omitted generic placeholder identities and kept ground limited to Defense/Movement. The serialized world was unchanged. This establishes catalogue projection/grouping for that fixture, not native eligibility, database authority, live-game behavior or scale.

An isolated browser preview mounted the actual menu with sample categories: Gather had available choices, Create contained one known blocked craft, and Equipment was empty. Equipment was gray, disabled, had no submenu arrow and remained closed on native click. Create was gray but remained an accessible submenu trigger; Right Arrow opened its real blocked craft. Mouse hover and keyboard focus showed that craft's description and missing-input reason. Enter dispatched no command. Screenshots were visually inspected; the preview used no saved world, live game server or provider.

Work remains proportional to the returned choices plus permitted categories, prepared on existing menu refreshes. Generic family-prefix rescans and fabricated leaf allocations are removed; no new polling, cache or world query was added. No latency/capacity claim is made.

Focused action-search testing, TypeScript checks, a production Vite build to private temporary output, formatting and scoped diff review pass. The existing PlayCanvas externalization and large-bundle warnings remain. PostgreSQL-backed catalogue tests were not run because no disposable-test database URL was supplied; the focused producer probe uses simulated authority/availability instead. Complete live-game, other-browser and assistive-technology qualification remain outside this isolated evidence. Owned preview tabs/server are cleaned up after checking; at the end of this recorded verification, edits remained uncommitted in the shared checkout for parent integration.

## Categories left behind by hidden walking — October 15, 2026

The previous category-label change left Movement visible after the client removed its only Walk here row. The menu now compares the returned choices with the choices it can display: categories whose entire returned membership was omitted disappear too. This also covers rows removed when their target leaves view. Categories containing a remaining real action stay, including known blocked actions; separately supplied genuinely empty categories retain the existing gray disabled presentation. The comparison is reused across search edits and adds linear work in returned choices/categories only when the catalogue or permitted displayed choices change, with no request or polling added.

An isolated browser preview mounted the actual menu with a synthetic Wooden box, one walking choice, an available pickup and a blocked pickup. The Movement category and walking row were absent, both pickup choices remained under Possessions, keyboard focus exposed the blocked pickup's description/reason, and Enter dispatched no command. A separate sample category containing walking plus Stop current work retained that category with exactly one visible choice. The box screenshot was visually inspected. These fixtures qualify menu presentation and dispatch only; they do not prove native box contents, carrying limits or action admission in the running world.

TypeScript, production TypeScript checking, a Vite production build to private temporary output, the existing focused action-search test, formatting and scoped review pass. Existing PlayCanvas externalization and bundle-size warnings remain. The parent game and saves were untouched; owned preview/server cleanup follows verification. No new server behavior or database contract changed. At the end of this recorded verification, changes remained uncommitted for integration in the shared checkout; complete live-game, other-browser and assistive-technology qualification is outside this isolated evidence.

## Camera and settings on the stand-alone Rust server

The existing Chromium camera check signed into Rust and exercised right-drag, pointer cancellation, lost capture and window blur. Every cancellation preserved the next usable context menu. The browser sent no gameplay commands, and the signed usage read showed no model calls.

The settings check resumed the restored world through its actual control. It switched themes, set 130% scale and reduced motion, and opened Character and Inventory at 390 × 844. The panel, close control and pause control fit inside the viewport. The current play controls remained reachable. Reload preserved the theme, scale and reduced motion. This case uses the retained Character panel. World Agent still has its separate deferred coverage.

Both cases used executable `d8079fdf4645`, release manifest `35e2c56faedb` and independently restored PostgreSQL databases. The [shared browser fixture](../../tests/fixtures/rust-browser.ts) starts that executable directly with Node absent from its path. It needs an explicit loopback test database and the exact executable, release and current-format backup paths. It stops the listener and drops its database after each case. Initial settings checks needed an explicit Resume and an exact inventory panel locator. Archive `nsc04-rust-browser-fixtures-20261123`, manifest `3ca3be079657`, contains both results and the screenshots. The completed checks, TypeScript, formatting and network validation passed. The unit suite and gameplay speed measurements were excluded.

### Reaching the lookout from the browser

The [existing elevated-scene check](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/tests/browser/spatial-world.spec.ts) clicked the actual deck, sent one signed movement command for `lookout-deck`, and waited for the active clock to carry the player to its surface three metres above the ground. Camera rotation, perspective, rotation lock, Alt cutaway and Shift-drag passed. Reload preserved the camera choices. The initial projected point lay under the minimap. The passing case used another point on the same deck and checked that the canvas received the click. The screenshots show the approach, ramp and raised deck. The minimap shows its artwork fallback in this fixture. The [separate asset check](game-asset-storage.md#preparing-a-stand-alone-runtime-asset-mount--november-22-2026) covers signed artwork delivery.

The test used Rust tree `3554e437df0d`, executable `39dd07b0ae08`, browser `9789860819ab` and backup manifest `a4f54982e3e3` on November 24. Manifest `f4a365750e9a` in `nsc04-rust-lookout-browser-20261124` identifies the passing run, both screenshots and earlier setup attempts. It stopped its listener and removed its disposable database.

The two existing [landscape renderer checks](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/tests/browser/landscape-resources.spec.ts) also enter the signed Rust game. Their test stream gives the actual renderer controlled changes to the starting layout. Replacing scenery and adding and removing the same deck ten times retained the original terrain and released the replaced geometry. After a real graphics-context loss, the renderer drew again, accepted the next scenery change, and sent one signed Walk request for the actual lookout deck. Camera rotation still worked. These checks exercise client rendering with controlled geometry, while the separate elevated-scene case verifies the real saved-world movement. The initial login dropped the profiling flag, leaving the test without its counters. Explicit sign-in before opening the diagnostic URL resolved the setup. Both cases passed using the same executable and client and closed their disposable databases. The `nsc04-rust-landscape-browser-20261124` archive has manifest `d4aa1d2ae6a5`.

## Rust action search and ordinary gathering

The same signed player saw the exact Gather row in the target menu and in All actions. Chromium found the reeds by target name and displayed the action's Time and Yields. Command-click accepted one action. Ordinary saving reduced the reeds from 48 to 47, and cold reopening recovered the original receipt. The signed caller rejected forged, stale and raw target IDs. The scoped ground menu also kept its own action context.

In a separate world, All actions selected the installed cutting-stone method and exact hammer. The work kept that hammer held through restart, refused the wrong tool, spent the original flint and saved one cutter. The original receipt recovered again after reopening. This case qualifies the cutting-stone method on its own.

Gather used tree `565a020df618`, executable `a4db2778b71e` and report `9e3b24c1`. The cutting-stone method used tree `3554e437df0d`, executable `39dd07b0ae08` and report `a9951bb35c1b`. Both closed their disposable databases. The earlier menu exposed only two of twenty known recipes. The additional methods have their own execution checks.

The [existing action-menu check](https://github.com/Macrofold/OpenLegend/blob/6829469f41bb4672e8ccfc0fc5c9c53c1d6a610c/tests/browser/actions.spec.ts) also passed with executable `7177869a29cb`. The first Escape closed the visible tooltip and the second closed the picker. Arrow navigation kept the exact disabled Gather row reachable while paused. Enter left the player's action unchanged. Reopening kept the saved pause, and the new tab rediscovered the same reeds after resuming. The paused menu then showed the new reference as unavailable. Earlier attempts used the old tab's reference or waited for a new observation while still paused. The `nsc04-actions-network-browser-20261124` archive records both attempts and the passing result, with manifest `70cb4c2af814`.

One signed Main menu returned seven categories in the same view. The player stood by a usable hearth with a scar and had known crafts, visible resources, a practice target and people nearby. Opening a nearby pile added its exact Pickup row. All actions included every group once on two reads and started no action. Earlier setups left the pile's contents unknown, so they only covered six groups. The list now funds each additional category instead of using six fixed slots. Executable `51535373c681` on tree `2400df43fdfd` passed result `3c81bf0c45c3`. Archive `nsc04-mixed-action-categories-20261124`, manifest `1c8b84911f3c`, includes the setup failures and passing result. The listener and disposable database closed.

### Pickup, fishing and the equipped-item shortcut

The target menu and All actions returned identical currently permitted choices for a ground stack, a fishing spot and a practice target. The browser found the ground stack by its item name, picked up three of eight, and reopened with five still on the ground. The signed fishing caller kept the stock unchanged while reading both menus, used the exact newly made River line, saved one catch and cooked it. The exact requests and possessions survived a cold open.

Chromium used **T** and clicked the actual practice target. The request named the equipped Field sling and the exact ammunition lot. One release used one stone and appeared in that player's Skills. Forged targets and the wrong item were refused. After the accepted unequip updated the live view, the open targeting hint cleared and the same equipped-item request was refused. The original shot and unequip receipts reopened once with the sling still unequipped.

The joined Rust tree was `565a020df618` and executable `a4db2778b71e`. The catalogue archive `nsc04-action-catalogue-20261124` contains fishing `a6c583fc16c7`, ground pickup `811da0edc4d3` and earlier attempts. The equipped case is `74f23e959ca6` in `nsc04-resource-targeting-20261124`. The earlier equipped fixture used a conflicting variable, then projected at the wrong zoom, and later expected a notice after the targeting mode had already closed. The passing case observed the real live removal of an active targeting mode. All completed checks stopped their listeners and removed disposable PostgreSQL databases.
