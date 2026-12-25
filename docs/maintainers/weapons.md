# Weapon work

Owns delivery of the [weapon set](../worlds/base/weapons.md). The [technical design](../projects/frontier-weapons-tech-design.md) explains how to add a weapon and how to build the open tasks. Strike shapes, regional injuries and projectile drawing stay with [CTR11–CTR14](combat-and-threat-responses.md#physical-combat-contact-delivery).

- [x] **WPN01 — Weapons that can be made, found, equipped and used.** Two craftable spears, six other early weapons, four iron weapons, bolts, salvaged iron, methods, written records and the smith's satchel, all from authored content. Exit: the [verification list](../projects/frontier-weapons-tech-design.md#verification) passes on the Rust server. [Evidence](../verification/frontier-weapons.md)
- [x] **WPN02 — Weapon facts in the inventory.** The server sends damage, chance, reach and timing for an inspected item. Exit: each weapon's facts match its definition. [Evidence](../verification/frontier-weapons.md)
- [ ] **WPN03 — Finished artwork.** A model of every weapon with an independent review, private archive and study record. Exit: Mike accepts the set.
- [ ] **WPN04 — Pictures in the player.** Publish one picture for each weapon and pin it. The study holds a rendered picture of each; they stay private until Mike accepts the set. The knife, field sling, arrow and Wooden shield still show small pixel pictures, so decide whether to replace those in the same change. Exit: the packaged player shows the right picture in the inventory, hotbar and crafting list. Depends on WPN03. [Steps](../projects/frontier-weapons-tech-design.md#1-pictures)
- [ ] **WPN05 — Weapons in the hand, on the ground and in motion.** Follow the [design](../projects/frontier-weapons-tech-design.md#2-a-weapon-in-the-hand). Exit: a player sees what they and visible others hold, across a quick swap, loss of sight and both character systems; a lone dropped weapon looks like itself; a strike has a readable swing. Depends on WPN03. Coordinate with CTR11 and CTR13.
- [ ] **WPN06 — Experiment: residents who know weapon methods.** [Compare](../projects/frontier-weapons-tech-design.md#performance) before changing [WPN-L02](../limits/weapons.md#wpn-l02--who-starts-with-weapon-methods). Needs live AI spending.
- [ ] **WPN07 — Play tuning.** Play the opening with each early weapon and the Watchpost with iron. Check that the knife is not always the best answer and that a crossbow does not make hunting trivial. Change one value at a time.
- [ ] **WPN08 — Read a carried record.** The open satchel offers **Learn**. A record taken away has no button to inspect it in the Unreal player, so nobody can learn it later or from a gift. The server already accepts the inspection: `inspect-inventory` with the item, its container and the container's revision, after which the inventory offers **Learn**. The field sling record has the same gap. Exit: a player opens a carried record, sees the method and learns it.

## Maintained records

- [Weapons](../worlds/base/weapons.md) · [limits](../limits/weapons.md) · [design and project resync](../projects/frontier-weapons-tech-design.md)
