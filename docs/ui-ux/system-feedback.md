# Search, feedback, settings and save/load

[Handbook](README.md) · [Controls](controls.md) · [Save/load contract](../save-and-load.md)

## Every operation has a readable state

A reusable asynchronous surface needs a contract for initial, loading, ready, empty, failed and stale states, plus partial results when supported. An empty array must not ambiguously mean all of these.

| State                    | What the player should understand                                        | Wrong implication to avoid                       |
| ------------------------ | ------------------------------------------------------------------------ | ------------------------------------------------ |
| Not yet requested        | What opening/searching will do                                           | Pretending the collection is empty               |
| Loading                  | What is being retrieved and whether an old view is usable                | Erasing the interface or fake progress           |
| Truly empty              | Nothing exists in the requested permitted scope, with a useful next step | Suggesting retry will create data                |
| No matches               | Data may exist; show scope and filter recovery                           | Saying the player owns nothing                   |
| Partial/windowed         | What was examined and how to continue                                    | Calling a page complete                          |
| Unavailable/unauthorized | Why it cannot proceed, without hidden facts                              | Mystery disabled buttons or misleading emptiness |
| Stale                    | Which facts may have changed and actions await refresh                   | Making an old price/quantity look final          |
| Failed                   | What did not finish, whether anything changed, and recovery              | Disappearing errors and lost work                |
| Completed                | The actual authoritative result                                          | Treating dispatch as success                     |

Put feedback where the action happened. Preserve stable panels, selection and readable prior content during safe refresh. Block the operation whose prerequisites are stale, not the whole game. Do not disguise error/unknown as zero or a successful blank response.

A loading control retains its action identity, accessible name and geometry. Use the shared `LoadingIndicator` / `LoadingScope` owner: visual loading feedback appears only after **500 ms** of continuous waiting, then disappears immediately on completion or failure. Use a spinner, not transient “Searching…”/“Loading…” replacement text; retain useful same-owner content while refreshing. Center one spinner horizontally and vertically within the panel or dialog that owns the pending work, as an overlay that does not move controls or replace readable content. Concurrent readers share that owner; a child popup does not place its spinner in the background panel. Busy buttons use that same owner and retain their labels. Pause, hidden views and disconnected optional reads are not loading: drive pending feedback from a real active request, not missing or stale data. `LoadingDialog` and `LoadingRegion` provide the shared boundaries; avoid per-component positioning and timers. Disable duplicate or unsafe submissions immediately, independent of the visual delay. This is a presentation delay, not a request debounce, minimum animation duration or operation deadline. Meaningful persistent uncertainty and actual work progress still need readable explanations. [UXL13](../limits/ui-ux.md#uxl13) records this owner-selected policy, superseding the earlier task-specific-delay guidance.

Distinguish local input echo from network/storage/model duration. An arbitrary sub-500ms mutation target is not a valid promise for saves or AI work. Performance terminology and proposed local targets are separate in [UXL05](../limits/ui-ux.md#uxl05).

**Accepted NST target; implementation pending:** [shared NPC speech streaming](../projects/npc-speech-streaming-feature-spec.md) displays each approved, durably committed passage as permitted speech. The loading-indicator delay must not delay those accepted words. The selected 250 ms continuation coalescing target is a server batching choice, not a display guarantee, progress percentage or countdown. An interrupted utterance retains its accepted words and a quiet lifecycle marker in Events; technical request failure stays with the originating request's permitted feedback. Never manufacture an NPC error line or retry generation because a caption or connection closed. The [technical design](../projects/npc-speech-streaming-tech-design.md) and [NST tracker](../maintainers/npc-speech-streaming.md) own delivery, recovery and qualification.

## Automatic recovery

Let the player keep playing through a delayed, lost or malformed response. Recover from the current authorized object automatically. Keep the draft, selection and other eligible controls usable. Normal actions settle on live acceptance. Explicit Save confirms durable storage. A transient failure needs no player-operated check, retry dialog or toast. A sustained outage gets one accessible status where it affects play. A real gameplay refusal, conflicting edit, changed permission, destructive choice or new paid attempt may require a decision. An unknown mutation must never be automatically repeated or shown as successful. [Native handling and surface inventory](../projects/unreal-gameplay-requests-tech-design.md#3-let-the-client-handle-ordinary-failures)

## Search is a scoped read, not a side effect

Use a persistent label/accessibility name, informative placeholder and unambiguous clear utility. Catalogue search differs from choosing a form value. Typing or changing a search query is read-only. Enter follows the named control’s contract: ordinary action search may deliberately execute its selected available action, while unmatched text can open an editable invention draft that still requires explicit Send. A record search or an unmatched query must not silently equip, buy, move, generate or activate anything.

Keep scope, filters and continuation together: **this container**, **this conversation**, **perceived events**, **known people**. Broad search uses a permitted server endpoint, not hidden-world data downloaded and filtered visually. Place search according to its importance to the task, and clearly distinguish any local search from a broader entry point. Apple's searching guidance supports intentional location and scope, not the same toolbar on every surface. [S13](research.md#s13)

Retain query/context when returning from detail. Use stable identity, explicit ranking/sort semantics and ties; late results must not jump focus. Ignore old query/actor/scope/generation results and immediately invalidate unsafe selectable rows after query changes.

Current subject search debounces by 150ms; [QU15](../limits/interface.md#qu15) retains that reported shared value. Debounce network work, not text entry. Local filtering may need no debounce; expensive work needs measurement/better queries, not an unexplained longer delay. This differs from end-to-end latency and [UXL05](../limits/ui-ux.md#uxl05).

Provide recovery: change query, clear filters, widen scope only when supported, or continue older/remaining records. Never suggest broadening to private data. Bounded per-request work can preserve complete permitted access through continuation. Recent-search suggestions, if added, require an explicit storage/scope/clear-history policy; they must not resurrect a private query in another account or world.

## Classify navigation, drafts and persistence

The [gameplay I/O design](../projects/gameplay-io-isolation-tech-design.md#client) separates request reconciliation from local persistence. Converted pending requests survive a same-process reconnect through their scoped owner. A full client restart reads current server state without replaying forgotten intentions. Unreal reconciles scoped requests and edits automatically, including the former **Check nickname** flow. Keep truthful uncertainty and deliberate Retry/Cancel/Apply actions distinct from read-only reconciliation. Browser creator requests and unsent private drafts use scoped process memory through panel changes and reconnect. Reload or exit discards that memory. Explicitly server-saved drafts remain. Device preferences use the [asynchronous snapshot adapter](../../apps/client/src/preferences.ts). [UIUX23](../maintainers/ui-ux.md#uiux23) owns the remaining fault and performance checks.

Do not adopt “put all state in the URL.” Decide what the state means, who may see it, how long it persists and what restoration does. Vercel's deep-link guidance is useful for navigation, not a reason to expose private work. [S07](research.md#s07)

| State                                              | Appropriate ownership                               | Boundary                                                                                                       |
| -------------------------------------------------- | --------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| Sharable view/filter or permitted object reference | URL when the feature supports meaningful navigation | Validate current permission on opening; the URL grants no authority                                            |
| Popup, hover, drag and temporary focus             | Local interaction state                             | Restoring a page must not resume a half-finished gesture                                                       |
| Unsent message or dirty editor                     | Existing scoped draft owner                         | Do not put private text/credentials in URLs, analytics or broad diagnostic logs; define retention and clearing |
| UI scale, accessibility or camera preferences      | Existing account/device preference owner            | Distinct from gameplay rewind and another user's settings                                                      |
| Trade, save, installed invention or world effect   | Authoritative server state/receipt                  | Browser navigation or local storage cannot establish completion or authorization                               |

Preserve safe navigation through Back/Forward or panel return when supported, including list position. Do not serialize every component boolean or duplicate writable authority. On account/world changes, re-scope or clear sensitive retained state according to its owner before rendering it; a stale key prefix alone is not an access policy. New persistence, telemetry or history collection is a feature decision, not automatically authorized by these recommendations.

## Selected stealth feedback

The [selected HUD contract](../projects/stealth-player-experience-tech-design.md#hud-sensory-presentation-and-target-behavior), tracked under [SPX](../maintainers/stealth-player-experience.md), reuses Current work, captions and Events. A submitted crouch request is pending until native admission and completion; a body that cannot stand remains crouched with a permitted explanation. **Watching** describes actual maintained observation; **preparing for danger** and any later preparedness feedback require their separate authoritative conditions. Stop/expiry removes only the work it owns.

Show a sound's earned uncertainty and age, last-seen facts as historical, and own mechanically relevant startle consequences without invented injury or another person's private readiness, emotion or detection state. Current visual values retain B's original sample time until a new admitted sample; publication or animation cannot refresh them. Own effect feedback cannot implicitly choose the still-open controlled-player appraisal policy, including a retained NPC appraisal after control transfer. An unperceived miss produces no player cue. Equivalent captions, contrast and reduced-motion feedback preserve the same evidence precision as audio and animation. No global “enemy sees you” indicator is inferred from hidden NPC state. These are designed targets; runtime, accessibility and player qualification remain open.

## Notifications: match interruption to consequence

| Importance and duration                             | Appropriate presentation                                                    |
| --------------------------------------------------- | --------------------------------------------------------------------------- |
| Immediate local acknowledgement                     | In-place change or brief nearby status                                      |
| Noncritical background completion                   | Quiet notice linking to result                                              |
| Needed later                                        | Persistent history/inbox or durable panel state                             |
| Recoverable current-work failure                    | Inline error retaining draft and repair/retry                               |
| Storage failure or unresolved consequential outcome | Persistent visible status until resolved/acknowledged, not only timed toast |
| Decision requiring exclusive attention              | Bounded dialog only when proceeding without it would be unsafe              |

Do not announce every stage or duplicate one event as toast, banner, modal and chat. Deduplicate by identity, not equal text. Aggregate repetitive low-importance events with access to underlying permitted history. Avoid escalating quiet simulation updates into attention alarms.

Inventory and Current work keep a successful command's existing receipt beside the visible task. If the player hides that task before completion, a global notice remains available. An Activity result also belongs to the original task: opening another task must not silence the earlier result merely because the Activity panel is still open. Refusals and uncertain outcomes retain their existing local recovery and global notice. This follows task ownership, not matching message text, and does not certify that a status inside a scrollable panel is currently within the viewport. The [implementation decision](../projects/game-interaction-redesign-tech-design.md#keep-activity-success-with-the-current-task) records the lifetime distinction.

Carbon's notification distinctions reinforce selecting the surface by context, action and persistence. Do not import a version-specific notification's automatic focus behavior wholesale. A background completion should not steal focus or displace typed text; reserve intentional focus moves for an active task/error/decision that requires them. [S10](research.md#s10)

Respect current per-character notice/history limits, including [LA223](../limits/interface.md#la223) and hearing/caption owners. Three overhead notices is not a universal license to discard all later notifications; critical failures and missed information need recovery.

A timed notice cannot be the sole important failure/action route. Use live regions deliberately: polite normal status; assertive only when interruption is warranted. Per-tick meters must not continually interrupt screen readers. Reduced motion removes animation, not the information.

## Settings, menus and preference persistence

The [whole-interface design](../projects/game-interaction-redesign-feature-spec.md#settings-controls-help-and-accessibility) applies this to the existing entry, settings/help, graphics/profile, invention-policy, save/load and operations surfaces. Keep device preferences, player-profile writes, world policy and account/access actions visibly distinct. Preserve automatic sole-tab entry and the existing other-tab Resume contract; a loading/error screen must distinguish denied access, connection failure and broken rendering. The [coverage map](interface-coverage.md#entry-settings-and-world-administration) identifies actual owners and evidence instead of assuming a new generic settings flow replaces them.

Group by goals: controls/camera, readability/accessibility, audio/captions, gameplay preferences and authorized creator/operator settings. Keep accessibility discoverable before the player is stuck. Settings search should take them to the real setting/group.

Show current value and explain its effect. Reversible local appearance can preview immediately with reset; coordinated/consequential changes use staged Apply/Save. Do not silently mix models. **Reset this section** differs from **Reset all settings**; presentation reset is not a world reset.

Browser preference changes apply immediately and coalesce after 250 ms without another change; camera gestures offer their final snapshot only when the camera actually changed. This provisional persistence delay is not an input delay. One IndexedDB writer retains only the latest dirty value per existing key. Private drafts, request bodies and credentials never enter that store; failures can lose a recent preference, not undo the live choice. Late initial reads cannot override a newer choice, and account-owned handles are revoked on owner loss.

Account/device presentation preferences stay separate from gameplay saves where the owner specifies. Rewind must not restore someone else's UI scale, sensitivity or accessibility setup. Autosave operator controls and creator permissions retain their authority boundaries.

Advanced is for specialist options with summaries of hidden non-defaults. Do not bury text size, captions, camera recovery, help or the only load/recovery route behind unlabeled overflow. Essential configuration should not require console commands or pasted scripts; Blizzard's Classic UI follow-up illustrates replacing temporary script workarounds with discoverable settings. This is a design direction, not authorization to add every imagined setting. [F16](research.md#f16) [S20](research.md#s20)

## Save UI: show what is durable

The [recovery interface](../projects/game-interaction-redesign-feature-spec.md#saves-checkpoints-and-recovery) keeps ordinary progress in the HUD, local Restart in Unreal and requested point status in Operations and Lab. Acknowledging a failure records that it was read. It does not repair the file. Operations overview remains public and read-only, while invitation/access and maintenance forms retain deliberate authorization, revision and timezone choices.

Saving is a trust contract. Distinguish **queued**, **capturing/writing**, **durably saved**, **failed** and **outcome not confirmed** where the backend has those states. Dispatch or a disabled button is not a receipt. Retain the last confirmed save independently of a pending one.

Identify world/character, label, manual/automatic origin and timestamp meaningfully. Order by actual capture/order information, not invented browser time. Relative age helps scanning; exact timestamp/timezone resolves ambiguity. No fake thumbnail or percentage when unavailable.

A save failure must not destroy the current world or last known-good save. Provide a persistent reason and safe retry under the current contract. Timeout/panel closure is not success. Never automatically delete saves, clear storage or reset the world as error repair.

The [save/load owner](../save-and-load.md) distinguishes background simulation persistence, synchronous command effects, checkpoints and recovery. These guarantees are unchanged; background work does not acquire zero crash-loss through optimistic copy. Describe the guarantee relevant to the actual save action rather than conflate all persistence into a green check.

## Load and recovery

Provide enough context to choose the correct state; distinguish Load, Rename and Delete and separate destructive controls. Opening a row is inspection, not immediate load. Before replacing gameplay state, use existing confirmation/recovery; explain what is replaced and whether current progress is preserved.

Validate current-format integrity before presenting a save as loadable. Follow the root [development save policy](../../AGENTS.md#development-save-policy) for incompatible development data; UI convenience grants no additional migration, reset or deletion permission. Credentials, real spending/accounting and preferences stay separate from rewind.

If preserving the current world fails, do not imply load can safely proceed. An uncertain restore outcome stays uncertain until reconciled, rather than guessing success and resuming against inconsistent data. Reconnect/retry must establish actual world/save identity before another destructive operation.

Keep a confirmed server result known even if an optional local write fails; no browser-storage cleanup gates completion. Release only the matching in-memory request, so an older completion cannot clear a newer operation. A later unavailable read must not erase confirmed success. [OL03](research.md#ol03) records the earlier cleanup failure that this boundary removes.

Future cloud-conflict UI should compare meaningful identities/timestamps, offer deliberate choices and preserve versions where supported. That is a future pattern, not authorization to add cloud sync or invent its guarantees.

## Failure copy that helps

Use concrete copy such as **Could not save this world. Your previous save is unchanged. Retry.** only when the backend establishes those facts. Say **Save outcome not confirmed** when uncertain. Avoid a lone **Something went wrong**, raw codes as titles or cheerful wording that minimizes possible loss.

Offer diagnostic details progressively without secrets, private records or unfiltered provider payloads. Keep recovery near the error and retain input rather than sending the player through global Settings to repair a local issue. Alerts should earn their interruption with an important actionable consequence; a common genuinely undoable operation does not need repetitive confirmation. Existing protected approvals remain. [S14](research.md#s14)
