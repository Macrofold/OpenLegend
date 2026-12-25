# Items, ground piles and possession

This specification owns the base world's item creation, portability, pickup and drop behavior. [INV-01/02](../../repertoires/actions.md#inv-possession-transfer-and-containment) are ordinary uses of an installed world capability, not invention or universally available foundation actions. The [action-capability contract](../../action-capabilities.md#12-manipulation-transfer-and-process-use) owns generic parameter binding and admission.

## Portability

**Portable** is a boolean property of an item definition, not a status effect, actor status, material tag or inference from its name. The installed item-handling mechanic consumes it. An absent property is not portable. All initial base-world inventory definitions are portable; its authored `defaultPortable` policy makes newly admitted inventory inventions portable too. A future bound-item mechanic may add separate acquisition/release constraints through the same handler, when needed.

For planned changes to reachable property and disclosure, use [physical access](../../technical/goals-and-intentions/social.md#2-separate-property-concerns-from-physical-admission) and [immediate exchange](../../technical/goals-and-intentions/exchange.md).

The base world's handling policy enables pickup/drop for the `person` body profile, with reach 1.6 world units and one simulation second to collect a pile after approaching. These are authored defaults, not rights inherent to all creatures or worlds. The policy is saved with the world. Properties, scope, current body capability and actual quantities are rechecked at authoritative execution. UI labels grant no authority.

## Cordage manufacture and reuse

The trusted `base:cordage` family makes a homogeneous, portable cord item from two actual native prepared-fiber items with `fiber` and `flexible` properties. It takes 60 game seconds and produces one item, with `binding`/`flexible` properties and packing load one. [The authored recipe source](../../../packages/domain/src/worlds/base/config/first-playable/recipes.yaml) supplies this arithmetic and the ordinary known cord method. Both execute through native crafting; their knowledge and invention provenance stay distinct, and neither inherits extra input effects. Fiber cleaning consumes two raw fiber units and produces two prepared units in 48 game seconds through the same recipe owner. The proposer chooses an eligible definition and bounded names/descriptions, with no strength, yield or other mechanical parameter.

Only the trusted compiler issues the `base:binding-material` interface, version 1, with one binding unit per physical item. The exact admitted producer, output, family and dependencies must still reproduce before a [woven container](camp-containers.md#first-family-rules) can consume it. Tags, names, copied metadata and finished weapons/containers are insufficient. The producer's fiber role stays native-only, so this is one supported manufacture-and-reuse edge rather than recursive crafting.

Installation teaches nobody and creates no supplies. Authored starting grants identify their selected learners and methods; invention teaches its inventor, and record learning teaches the actual reader. Possession of verified cord permits consumption as binding without revealing or teaching a private manufacturing technique. The ordinary material and inventory views show the cord's actual name and supported use. Crafting consumes real accessible unclaimed stock at work start; cancellation does not refund it. Exact technique checks fence work start, completion and current-format reopening; missing/changed meaning refuses output or activation rather than guessing a replacement.

[NP03 evidence](../../verification/camp-life.md#np03--manufactured-material-reuse-october-3-2026) covers actual gathered/prepared stock, two names and container sizes, conservation/cancellation, private ingredients, forged/stale/malformed inputs, native alternate fiber, browser Apply/Craft/storage and PostgreSQL active-work reopening. It establishes native and supplied-proposal behavior; live model invention or autonomous chain selection is unqualified. [RF01](../../limits/inventions.md#rf01--world-owned-recipe-families) owns the finite interface scope and expansion trigger; [NP03](../../maintainers/parallel-batch-02-foundations-and-usability.md#np03--craft-with-an-invented-material) tracks delivery.

## Ordinary authored methods and river food

The [river profile](river-fishing.md) supplies a starting known River line method and one compatible trusted tool family. This ordinary world-authored knowledge is labelled **World method**, without an invented-by attribution. Installing/knowing it creates no tool, materials or fish; real crafting uses the same family compiler, definition pins and ingredient consumption as other manufacture. Live invention remains separately admitted and attributed.

Raw and cooked river fish are real portable lots. The raw catch has no edible nutrition; its cooked output uses ordinary eating, packing, carrying, drop/pickup and recipient-consent offering. [Installed preparation](../../food-preparation.md) owns the generic transformation; the profile owns exact content and tuning.

## Ground piles

The [rewarding expedition profile](rewarding-expeditions.md) adds a finite portable lookout case and workshop satchel through the same ordinary ground-pile/container owner. Only permitted deliberate inspection shows actual nested stock; moving the case or record moves that same physical item, with no restock or hidden copy. The profile owns spear/method tuning. AV02’s native two-hand equipment support is now integrated; [AV01/AV02](../../maintainers/parallel-batch-05-adventure-defense-and-home.md) retain the player comparison and broader acceptance criteria.

A pile is a spatial entity holding item entities. Each active lot has one tagged placement: a world root, contained custody or an equipment attachment. Actor inventories, piles and admitted bags hold direct children without a second inventory list. Custody does not mean account authorship or legal ownership. Pickup/drop transfers existing quantities without creation or consumption. A complete unmerged transfer retains its identity; splitting allocates a new lot with lineage. Merge requires exact definition/unit pins, homogeneous state, matching ownership/provenance and no incompatible holds or active identity references. Individual objects and bags do not merge.

Several item types and multiple units may occupy one pile. Coincident placements on the same support merge; the initial positional tolerance is 0.01 world units. Nearby floors never share a pile. Removing the last stack removes the pile. Empty piles have no separate lifetime or inventory copy.

Visible piles expose their contents and quantities through ordinary perception. Unseen piles expose neither contents nor actions. Pile artwork disappears when the pile leaves the authorized view; it does not retain a last-seen ghost. This treats collection and loss of visibility alike without revealing which occurred. Hovering shows a bounded preview of the first eight stacks with an explicit count of the rest, placed to stay inside the viewport ([HV01](../../limits/interface.md#hv01)); **Look closer** opens the independent object inspector and its shared action browser. When the pile can be opened, Open deliberately inspects one bounded contents page before displaying Inventory. Later pages and nested bags need their own explicit inspection. When opening is unavailable, the inspector lists its already-perceived contents without granting remote access. In view selection opens the same inspector without replacing the list. The renderer overlaps representative item sprites into a small heap. Rendering uses up to 18 marks from the first 12 stacks and at most three marks per stack; this bounds artwork only, never stored quantities or the contents list. There is no falling-object solver, physical scattering or per-unit scene object.

## Pickup and drop

Right-click a visible pile. **Pick Up** lists portable stacks from its current detailed sight or current opened inspection page. With one permitted stack, **Pick Up** directly selects it. With multiple permitted stacks, **Pick Up ▸** opens a searchable pullout with each stack and quantity. A disclosed third-party claim appears beside the affected choice. **Pick Up All** appears first when the player can see every portable stack and none has a disclosed third-party claim. Nonportable contents remain visible but cannot be collected. Submenus support hover, click and keyboard interaction, with viewport-aware placement.

Pickup approaches through the existing supported movement path, then transfers the eligible selection. A single-stack request names its exact stack. Pick Up All selects all portable contents still in the pile at completion. If someone took one stack first, the remaining portable stacks can still move. Completion rechecks visibility, reach and availability. If none remain or any selected stack cannot transfer, the pickup moves nothing. Canceling movement does not transfer items. Loss of handling or action capability cancels pending pickup; loss of locomotion cancels a required approach but does not prevent collection already within reach.

Inventory item details expose **Drop** and a whole-number quantity selector for portable items. Drop places that quantity at the actor's current supported location, only where the pile body can fit. Unrelated work may continue; dropping an item or bag needed by an active action or reservation is refused, including dependencies inside the bag. Release or cancel that specific dependency before moving it. Equipment changes retain their separate active-work restriction. Equipping individualizes one unit; dropping the unequipped remainder leaves that unit equipped. Moving the selected unit detaches it. Player and NPC concrete action options use the same native commands. Ordinary pause, body and capability restrictions still apply.

For a visible divisible stack, the ordinary choice takes the whole stack. **Amount…** opens a separate picker showing how many are available. Confirming a number, even the displayed maximum, keeps that quantity exact through approach and work. A later shortage fails the pickup before any transfer. A compatible receiving lot keeps its identity, and the remaining ground stock stays visible. The installed handling policy supplies the pickup labels, group description and narration. [Single-stack evidence](../../verification/river-meal.md#stand-alone-rust-quantity-pickup) · [Grouped pickup evidence](../../verification/river-meal.md#stand-alone-rust-grouped-ground-pickup).

## Compatible held equipment

One attached placement is the saved truth for each held item. Its admitted definition names the places on the body it occupies and its supported uses; the body supplies available places. The [shield profile](shield-defense.md#compatible-equipment) owns this world’s hand combinations. Knife/gathering tool and shield can coexist, while current sling/bow ranged weapons occupy both hands. Equipping checks custody, body compatibility and all selected/conflicting reservations before atomically individualizing one unit, stowing only conflicts and attaching it. Stowed items remain the same carried items.

Drop or accepted handover removes the exact attachment through the existing custody owner; an offer alone moves nothing. Removing one item does not release unrelated equipment. Equipment queries use a rebuilt subset of the object placement index, with no actor field mirroring equipment and no saved acceleration map. Current-format validation rejects missing ports, overlapping occupied ports, stale pins or invalid individualized attachments. Body and port identities remain separate even when their names contain colons. Inventory equipment descriptions require every occupied port and show current Equip refusals, including busy work and an incompatible body. Clothing and other bodies require their own authored ports and permissions; no armor or socket system is supplied here.

## Facts about an item

An item definition can name facts worth showing, such as damage or reach, in `characteristics`: a path into the definition, a label, a unit and an optional scale. The server resolves them once when it installs the definition and shows them for items a person carries. [`items.ts`](../../../packages/domain/src/worlds/base/items.ts) supplies the shared facts for [melee and ranged weapons](weapons.md), so a new weapon needs none of its own.

## God creation

**God mode · Add item** in player inventory opens a searchable installed-item catalogue and quantity field. The existing character inventory editor remains available for other actors. **Add something ▸ Items** on the ground uses the same catalogue and creates a pile at the chosen support position. God mode may instantiate any installed item definition, including a nonportable one; it does not grant ordinary pickup permission, invent a new definition or call a model.

Creation is an explicit owner-authorized source operation. It accepts positive safe-integer quantities, checks the destination and commits through the ordinary world transaction. A repeated request ID with the same body cannot create another copy. No price, ingredient, discovery or ordinary acquisition requirement applies to this God tool.

## Persistence and extension

The woven bag has 24 integer packing-load units of
capacity, a load of 2 for the bag itself, and an admitted nesting-depth bound of 16. Its
contents, including nested bags, count toward enclosing capacity. Ordinary base materials
and newly admitted primitive item inventions have authored load 1; these are packing units,
not kilograms or a new global encumbrance law. Other worlds can supply different explicit
metadata. Unknown load cannot be assumed zero. Current definitions must supply the admitted
packing meaning, with exact definition pins preserving current identity and live-edit integrity.
The retained legacy packing-binding reader is a compatibility exception to retire under
[DF04](../../maintainers/production-data.md#df04--retire-residual-compatibility-paths), not a
requirement to preserve or convert older development definitions. Refuse incompatible input
without resetting or replacing it. Nonempty containers cannot be retired without a separate
content disposition.

## Shared containers and active work

Reachable, visible world containers and piles are shared by default. An admitted container
access list can restrict which actors may open/use it; absence means unrestricted physical
access, while an empty list denies it. Restrictions apply through the containment chain.
Carried bags remain private to their custodian unless the outer carried bag explicitly grants
access. Handing items to another person is an offer that only they can accept
([social rules](social.md#offering-and-accepting-possessions)); moving items directly into
another person's carried inventory is refused. Gift and reciprocal-barter choices disclose only explicit exact terms, never a list of the recipient's possessions. Acceptance rechecks the named goods privately.
Declared ownership remains separate from these permissions and from human-private notes.
Creator controls can set/clear restrictions on world containers and their own carried bags;
ordinary actors cannot grant themselves access. This is a physical-access foundation, not a
lock-picking or contested-ownership mechanic. Immediate reciprocal barter uses the same offer
and custody owners; it grants no title, container access or inspection rights.

Ingredient, food, ammunition and tool discovery includes accessible nested possessions.
Equipping a nested tool moves it into the actor's equipment location through the same object
owner. Transfer, split, merge and drop may coexist with unrelated work; operations touching
active action dependencies or reserved units, including descendants of a moved bag, reject.
A divisible stack can release its free portion while reserved units keep their original identity.
Equipment changes retain their separate active-work restriction. Reciprocal acceptance preflights both moves against
final net container loads, contents identity and ordinary claims before publishing either move.
Partial homogeneous transfers split before custody changes; whole individuals keep identity,
and reciprocal lots stay distinct rather than merging into the other promised source. Failure
discards the whole command draft. Existing gift merging and unrelated handling remain unchanged.
Exact offer terms retain whether the actual lot is splittable or must move whole, including an
equipped individual whose definition also permits homogeneous lots. Current-format saves must
retain this distinction; unavailable remembered details never justify guessing it from the definition.
[PX02 evidence](../../verification/reciprocal-barter.md) covers an invented individual tool,
conservation, changed contents/work/reservations, a full-bag net-capacity swap and database rollback.

Inventory supports scoped direct-child pages, search, breadcrumbs, split/merge and explicit
container movement. Merge choices come from the whole current container, filtered by the merge
admission rules, not only the displayed page. A page must restart when contents, custody or
current access changes.
Declared ownership can be corrected through the authorized creator control without moving
the item or granting access. Clearing it retains a monotonic revision. Ordinary hidden bag
contents and load totals do not become public through the bag's appearance in a pile.
[PO01–PO09](../../maintainers/persistent-objects.md) records completed foundation evidence and separate capacity limits.

Inventories, pile positions/contents, item properties, handling policy and pending pickup work are saved together. Fresh bundled-world creation supplies its authored handling policy and item definitions; current-format validation checks retained data rather than promising missing-default injection on load. The unused old object converter is part of DF04, not the current creation or loading contract. Saved-state changes follow the [development save policy](../../../AGENTS.md#development-save-policy).

Physical mass/volume, scattering, contested ownership/theft rules and additional pickup/drop restrictions require concrete mechanics. Freeform-language parameter binding belongs to the action foundation; it must call this same native transfer boundary rather than implement a second transfer path. Delivery dependencies and remaining work live only in the [tracker](../../maintainers/base-world.md).

The inventory panel refreshes when the player moves or its own inventory/context changes; use **Refresh** for newly nearby destinations or changes in a shared container. Every action rechecks current access and revisions. Constant background motion does not repeatedly clear an open inventory page.

## Proposed food-condition consumer

[DG19 changing supplies](../../projects/changing-supplies-feature-spec.md) proposes one condition-bearing food family using this same custody and quantity owner. Its [authored profile](changing-supplies.md) selects preservation and renewal; [CS02](../../maintainers/changing-supplies.md#cs02--food-condition-follows-the-real-material) requires coherent creation, active-work condition, splitting/merging, exact partial handling and last-unit consumption before decay is enabled. Current containers and food remain as described above. Neither a bag name, ownership change, pending offer nor a storage move grants freshness or access to somebody else's food history.

## Proposed heat and vessel consumer

[DG20 heat and materials](../../projects/heat-and-materials-feature-spec.md) proposes firing an actual clay blank into a useful finite vessel, with local material consequences in its selected profile. The same object owner must preserve the blank's progress, the finished vessel, actual contents and any surviving damaged material without duplicate output or pristine salvage. The [world profile](heat-and-materials.md) owns the new vessel and qualified fire materials; [HM02–HM04](../../maintainers/heat-and-materials.md) retain delivery. Existing woven containers remain available. A fired-bowl name does not supply liquids, serving, preservation, extra carrying strength or new access to another person's possessions.

## Maintained records

- Implementation: [Feature tasks](../../maintainers/base-world.md).
- Limits and constraints: [Bundled-world defaults inventory](../../limits/base-world.md).
- Manufactured material composition: [NP03](../../maintainers/parallel-batch-02-foundations-and-usability.md#np03--craft-with-an-invented-material), [INV-3/INV-6](../../maintainers/inventions-and-world-evolution.md#inv-6--composable-materials-assemblies-and-passive-world-processes) and [RF01](../../limits/inventions.md#rf01--world-owned-recipe-families).

## Proposed equipment loans and narrow returns

[The Clearing Tool Library](shared-equipment-and-institutions.md) proposes an exact individual-tool loan through the same object owner. It needs explicit asset/depot authority, real reserved compatible return room and a continuing exact return permission; current owner metadata, broad creator access lists and temporary work holds do not already supply those powers. A group name neither transfers title nor permits taking, consuming or pledging another person's stock. [INV-20.5g–l](../../maintainers/inventions-and-world-evolution.md#dg32--shared-equipment-and-scoped-institutions) retains this new consumer's implementation and full action-route qualification; current item behavior remains as documented above.
