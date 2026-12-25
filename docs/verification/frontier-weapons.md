# Weapon set — December 25, 2026

Evidence for [WPN01 and WPN02](../maintainers/weapons.md): the [weapons](../worlds/base/weapons.md) made, found, held and used on the Rust server.

## Setup

The release server and the full starting world were built from commit `8bc82ccd1` on a cloud worker (m7i.xlarge, Linux) and played through the same commands the Unreal player sends. A temporary setup step gave the player items and placed a target person; the game rules were unchanged. AI spending was zero, so no resident decided anything. The Unreal player was not run.

## Results

Every check passed.

| Check           | Result                                                                                                                                                                                                                         |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Inventory facts | 17 of the 18 weapons and the shield list the hands, damage, chance, reach or range, preparation and recovery in their definitions. The satchel, seen inside the open cache, lists its facts too                                |
| Strikes         | All 14 melee weapons took their exact authored damage from the target. Every blow landed inside the weapon's reach. A club ordered to strike from 1.58 m, beyond its 1.4 m reach, first walked to 0.98 m                       |
| Hands           | Sword and shield are held together, and so are the shield and the flail, dagger or hatchet. Every both-hand weapon puts the others away                                                                                        |
| Shots           | The staff sling hit for 12 and spent one stone. The crossbow hit for 36 and spent one bolt, and refused an arrow and a stone                                                                                                   |
| Early methods   | All eight are known at the start, spend exactly the listed materials and make their item                                                                                                                                       |
| Written methods | None is known at the start. Seeing or holding a record teaches nothing. Three were learned from the open satchel and two from records in the hand. All five then made their items from the satchel's iron with exact materials |
| Server restart  | The held glaive and crossbow, all five learned methods, the remaining bolts and the satchel's last iron and three records were kept                                                                                            |

The server was ready in 0.4–0.5 seconds and used about 150 MB of memory with one player connected. The player's 28 starting methods take 31.9 KB in the crafting list.

## Observations

- **Characters close in before they strike.** An attacker walks to the weapon's Approach distance, about 0.4 m inside its reach. A long weapon therefore gains most when the target comes to it. [Play tuning](../maintainers/weapons.md) should judge whether that is enough.
- **A shot order beyond range is not refused.** The character walks into range first. At 20 m the crossbow shot from where it stood, and the staff sling walked in to 10 m.
- **A bag inside a cache closes after each change.** The player must open the cache and the bag again after taking something or learning. That is the existing container rule, and it makes emptying the satchel slow.
- **A record in the hand must be inspected before it offers Learn.** The Unreal inventory has no button for that ([WPN08](../maintainers/weapons.md)); the open satchel offers Learn directly.

## Limits

The field sling was not in this run. One player and one target in an otherwise idle world. This does not measure server load, moving targets, accuracy over many attacks, live residents who carry weapons, or whether the weapons are fun and fairly balanced.
