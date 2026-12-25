# Weapons

This page owns the bundled world's weapon set: what each weapon is for, how a person gets it, and the values that make the weapons differ. The authored values live in [`resources.yaml`](../../../packages/domain/src/worlds/base/config/first-playable/resources.yaml) (items) and [`recipes.yaml`](../../../packages/domain/src/worlds/base/config/first-playable/recipes.yaml) (how they are made). The knife, Lookout spear and Camp hammer are authored in [`items.ts`](../../../packages/domain/src/worlds/base/items.ts). The bow, field sling and arrows come from [recipe families](invention-families.md).

Shared rules stay with their owners: [combat](combat.md), [ranged aim and flight](ranged-counterplay.md), [timed release](skilled-action-execution.md), [shields](shield-defense.md) and [regional contact](physical-combat.md).

## Three steps

1. **Found and simple.** The player starts with a knife, a field bow and six arrows. Wood, flint, stone, bone and cord make every early weapon. The player knows these methods from the start and can teach them.
2. **Found iron.** The [lookout](rewarding-expeditions.md) holds the iron-headed Lookout spear and the Camp hammer.
3. **Made iron.** The [Broken Watchpost](contested-watchpost.md) cache holds a smith's satchel with salvaged iron and one written method for each iron weapon. Its two occupants want to keep it.

## What each weapon is for

Damage is health points before armor, wounds and guard. Chance is the base chance that a strike within reach connects. Reach is the greatest distance at which a strike can connect. Approach is how close a person walks before striking. Both are metres. Prepare and recover are game seconds; 60 game seconds pass in one real second at normal speed.

| Weapon             | Hands | Damage | Chance | Reach | Approach | Prepare | Recover | Timed release | Why pick it                                |
| ------------------ | ----- | -----: | -----: | ----: | -------: | ------: | ------: | ------------- | ------------------------------------------ |
| Bone dagger        | Main  |      5 |    .85 |   1.2 |      0.8 |       4 |      12 | —             | Fastest strike; leaves a hand for a shield |
| Knife              | Main  |      8 |    .75 |   1.3 |      0.8 |       6 |      18 | —             | Starting blade; also a cutting tool        |
| Wooden club        | Main  |      6 |    .75 |   1.4 |      1.0 |      12 |      24 | —             | Cheapest; one branch                       |
| Quarterstaff       | Both  |      6 |    .85 |   2.0 |      1.6 |      10 |      24 | —             | Steady reach from one pole                 |
| Stone hatchet      | Main  |     10 |    .70 |   1.3 |      0.9 |      16 |      36 | Hammer        | Heavy one-handed blow beside a shield      |
| Flint-toothed club | Both  |     12 |    .70 |   1.5 |      1.1 |      16 |      36 | —             | Hardest early hit without a timed release  |
| Stone flail        | Main  |     13 |    .55 |   1.6 |      1.2 |      16 |      34 | Hammer        | Big one-handed hits, often misses          |
| Wooden spear       | Both  |      8 |    .80 |   2.2 |      1.8 |      18 |      36 | Spear         | Longest early reach                        |
| Flint spear        | Both  |      9 |    .80 |   2.2 |      1.8 |      18 |      36 | Spear         | Better point for flint and cord            |
| Lookout spear      | Both  |     10 |    .80 |   2.2 |      1.8 |      18 |      36 | Spear         | Found iron head                            |
| Camp hammer        | Both  |     14 |    .75 |   1.4 |      1.0 |      24 |      48 | Hammer        | Slow and crushing                          |
| Iron short sword   | Main  |     12 |    .80 |   1.5 |      1.1 |       8 |      22 | —             | Best all-round one-handed weapon           |
| Bearded iron axe   | Both  |     18 |    .75 |   1.6 |      1.2 |      18 |      38 | Hammer        | Largest melee hit                          |
| Iron glaive        | Both  |     15 |    .80 |   2.6 |      2.1 |      18 |      36 | Spear         | Longest reach of any melee weapon          |

| Ranged weapon | Ammunition | Damage | Steadiness | Range | Recover | Flight speed | Timed release | Why pick it                                                                         |
| ------------- | ---------- | -----: | ---------: | ----: | ------: | -----------: | ------------- | ----------------------------------------------------------------------------------- |
| Field sling   | Stone      |     14 |        .75 |     6 |      18 |          0.5 | Sling         | Learned at the workshop; its user improves with practice                            |
| Staff sling   | Stone      |     12 |        .65 |    14 |      30 |          1.0 | Sling         | Throws more than twice as far as a field sling, with less force and a slower reload |
| Field bow     | Arrow      |     18 |        .75 |    24 |      24 |          3.0 | Bow           | Quick and accurate at distance; its few arrows are not recovered                    |
| Crossbow      | Bolt       |     36 |        .85 |    30 |      90 |          4.0 | Bow           | One bolt can drop a deer; slow to load                                              |

All ranged weapons take both hands and use the shared 18-second shot preparation. A shot connects by flying into its target. Steadiness is the chance that it still connects when the target tries to duck; the inventory calls it Aim steadiness. Flight speed is metres per game second.

Choose by situation. In a long fight at arm’s length the knife and dagger do the most damage of the early weapons, because they repeat fastest. Longer weapons strike before a close fighter can. Heavier ones put more damage into one opening, which matters against an animal about to run. A raised guard halves one blow and then drops, so spend it with a quick weapon. Of the iron weapons, the sword does the most in a long fight, the glaive reaches farthest and the axe hits hardest. Every value is a starting point for [play tuning](../../maintainers/weapons.md).

## Making them

| Method                       | Known by       | Spent                                        | Kept tool            | Makes      | Work |
| ---------------------------- | -------------- | -------------------------------------------- | -------------------- | ---------- | ---: |
| Shave a wooden spear         | Player         | 1 straight pole                              | Cutting tool         | 1 spear    |  120 |
| Bind a flint spear           | Player         | 1 straight pole, 1 unworked flint, 1 cord    | Cutting tool         | 1 spear    |  180 |
| Carve a bone dagger          | Player         | 1 bone fragment, 1 cord                      | Cutting tool         | 1 dagger   |  120 |
| Bind a stone hatchet         | Player         | 1 branch, 1 flaked cutting stone, 1 cord     | —                    | 1 hatchet  |  150 |
| Trim a quarterstaff          | Player         | 1 straight pole                              | Cutting tool         | 1 staff    |   90 |
| Set a flint-toothed club     | Player         | 1 branch, 2 unworked flint, 1 cord           | Cutting tool         | 1 club     |  180 |
| Tie a stone flail            | Player         | 1 branch, 1 small stone, 2 cord              | —                    | 1 flail    |  150 |
| Make a staff sling           | Player         | 1 straight pole, 2 cord, 1 prepared fiber    | Cutting tool         | 1 sling    |  180 |
| Beat out an iron short sword | Written method | 3 salvaged iron, 1 branch, 1 cord            | Camp hammer or stone | 1 sword    |  480 |
| Beat out a bearded axe       | Written method | 3 salvaged iron, 1 branch                    | Camp hammer or stone | 1 axe      |  480 |
| Beat out an iron glaive      | Written method | 3 salvaged iron, 1 straight pole, 1 cord     | Camp hammer or stone | 1 glaive   |  480 |
| Build a crossbow             | Written method | 2 salvaged iron, 1 branch, 2 cord            | Camp hammer or stone | 1 crossbow |  600 |
| Make crossbow bolts          | Written method | 1 branch, 1 unworked flint, 1 prepared fiber | Cutting tool         | 4 bolts    |  120 |

The knife stays the only starting weapon that is also a cutting tool. A finished weapon is never accepted as a tool unless a method names it.

**Iron is found, not smelted.** Salvaged iron is old nails, straps and hinges. A smith works it cold with a hammer or a stone. The world has no forge, charcoal or ore, and no method needs them. The satchel holds 12 pieces and the four iron weapons need 11. Bolts use flint so a crossbow never runs out of ammunition for want of iron.

**The wooden spear is shaved, not fired.** Methods of this kind cannot ask for a lit fire, so its description promises no hardening.

## Who knows what

Each method states how it is learned:

- `authored-elementary`: the player and the four friendly residents know it on arrival.
- `authored-player`: only the player knows it on arrival. Residents can be taught through [ordinary teaching](practical-competence.md).
- `written-record`: nobody knows it. One readable record of the method exists in the world, and a person learns it with [Learn this method](rewarding-expeditions.md#rewards-worth-using).

Residents do not start with the weapon methods because every method a resident knows is offered to the AI model at each of that resident's decisions. [WPN-L02](../../limits/weapons.md#wpn-l02--who-starts-with-weapon-methods) records the reason and [WPN06](../../maintainers/weapons.md) the experiment that could change it.

## Limits of this set

- The staff sling and crossbow give no practice credit and have no aim spread, so they shoot exactly where they are pointed. [Practice and spread](practical-competence.md) belong to the sling and bow families, and these two are ordinary made items ([WPN-L05](../../limits/weapons.md#wpn-l05--no-practice-credit-or-aim-spread)).
- A weapon's shape affects a strike only through its values. [Fitted contact](physical-combat.md) covers the knife alone.
- Weapons never wear out or break.
- The Unreal player lists, equips and uses every weapon. It does not yet draw one in the hand, on the ground or in flight, and people have no swing for them ([WPN04, WPN05](../../maintainers/weapons.md)).

## Maintained records

- Implementation: [weapon tasks](../../maintainers/weapons.md).
- Limits and constraints: [weapon limits](../../limits/weapons.md).
- Related design: [how to add a weapon and how this set is built](../../projects/frontier-weapons-tech-design.md).
- Artwork: [Lookout spears](../../../art-direction/studies/2026-12-24-lookout-spear/README.md), [frontier weapons](../../../art-direction/studies/2026-12-25-frontier-weapons/README.md).
