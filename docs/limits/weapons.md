# Weapon limits

The [weapon set](../worlds/base/weapons.md) owns the values. This page records the restrictions behind them.

## WPN-L01 — Finite salvaged iron

**Value/scope:** 12 pieces in one satchel at the Broken Watchpost; the four iron weapons need 11. No source replaces them. **Status:** Current. **Restrictiveness:** Medium.

Iron marks the second stage because the world has no metalworking. A finite supply gives the guarded cache a lasting reward. A shared world with several players will want more. Add iron through another authored place, or a gathered source, when that need is real.

## WPN-L02 — Who starts with weapon methods

**Value/scope:** eight early methods are known to the player only. Five written methods are known to nobody. **Status:** Current. **Restrictiveness:** Safe.

Each method a resident knows is listed twice in every decision request, once for crafting and once for teaching, with no paging. Eight more methods would add about 16 entries (roughly 2.7 KB) to each of four residents' decisions. That costs money and latency on every decision and gives the model more irrelevant choices. The player can still teach one. [WPN06](../maintainers/weapons.md) measures the effect before changing this.

Each carried weapon also adds one attack choice per visible living target. The opening gives residents no extra weapons for the same reason.

## WPN-L03 — One kept tool per method

**Value/scope:** a fixed method can require one kept tool, chosen from a named list. It cannot require a fire, a workbench or two tools. **Status:** Current. **Restrictiveness:** Medium.

This is the shared [fixed-method implementation](first-playable-survival.md). Weapon methods name the most telling tool. Iron accepts a stone so a player without the Camp hammer is never stuck.

## WPN-L04 — Weapon facts in the inventory

**Value/scope:** a person's own inventory shows the facts authored on each carried item's definition: five for every weapon, and capacity and packed size for bags. An item seen in someone else's hands or in a container shows none until it is taken. Values come from the installed definition, never from saved state. **Status:** Current. **Restrictiveness:** Liberal.

An ordinary page holds a bounded number of entries, so this adds about 420 bytes for each weapon on the page.

## WPN-L05 — No practice credit or aim spread

**Value/scope:** the staff sling and crossbow use the shared shot rules without sling or bow handling. A bow strays by up to 2 degrees on a quick shot; these two fly straight. **Status:** Current. **Restrictiveness:** Medium.

Practice and spread belong to one definition, which finds its tool by recipe family. Extending it to authored items needs a family-free way to name the skill. Do that only if [play tuning](../maintainers/weapons.md) finds the crossbow too sure at long range; a slower reload or shorter range is a simpler first change.

## Maintained records

- Implementation: [weapon tasks](../maintainers/weapons.md).
- Behavior: [weapons](../worlds/base/weapons.md). Design: [frontier weapons](../projects/frontier-weapons-tech-design.md).
