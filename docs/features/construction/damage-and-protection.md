# Damage and protection

[Construction](README.md) · [Planning](planning.md) · [Parts and materials](parts-and-materials.md) · [Building work](building-work.md) · [Holding up and falling down](support-and-collapse.md) · [Site work](site-work.md) · [Rooms and living](rooms-and-living.md) · [Changing and repairing](changing-and-repairing.md) · [Homes and settlements](homes-and-settlements.md) · [NPC builders](npc-builders.md) · [World settings](world-settings.md) · [Scenarios](scenarios.md) · [Tradeoffs](tradeoffs.md)

Mara comes home to a hole in the back wall. Splintered wattle lies in the grass, and a cooking pot is gone. The other walls stand, the door is still Mara's, and most of the broken panel can be used again. Ada, who lives there too, heard the axe and hid. Tavin next door ran out with a lantern and saw a face. Mara now has a wall to mend, a name to think about and a choice about what to do next.

In the bundled world anyone can break into a building if they have the means and take the time. This page says how that works, who answers it, what it can't do, and how a world can forbid it.

## Breaking a part

**Damage goes to the part that was struck.** Nobody can attack "the house". A house has no health of its own. An axe swung at a wall panel harms that panel and nothing else.

- **You must reach it.** The striker needs to stand within reach of the part with nothing solid between the tool and the part.
- **A wall takes the whole blow.** Striking a wall never hurts someone standing behind it.
- **Work goes in strokes.** Each stroke does its share. Stop whenever you like, and the part stays exactly as harmed as it is.
- **Harm stays.** It lasts through leaving, saving and restarting until someone [repairs](changing-and-repairing.md#repair) the part. The next person to strike continues from there.
- **The part's condition shows it.** The four conditions are Intact, Damaged, Nearly broken and Broken. [What each one means](changing-and-repairing.md#condition).
- **If something rested on it,** the ordinary [support rules](support-and-collapse.md#when-support-is-lost) decide what gives way next.

A heavy part that falls can hurt someone underneath, after a warning. It never kills anyone and never traps them. [People under a collapse](support-and-collapse.md#people-under-a-collapse)

**What is left.** Most of a broken part's materials lie where it stood. In the bundled world that is three quarters. They are loose goods, so anyone can pick them up. Nobody breaking a part by force gets the part itself in one piece.

## How long it takes

A world sets a time for each kind of part, for **one person with the right tool, from Intact to Broken**. A thick post takes longer than a thin panel because there is more to cut. Holding something up adds no time.

| Part                                          | Bundled world | Right tool       |
| --------------------------------------------- | ------------- | ---------------- |
| Cloth or hide                                 | 3 s           | Any cutting edge |
| Shutter, barred from inside                   | 30 s          | Axe              |
| Wattle panel, thatch roof section, light pole | 45 s          | Any cutting edge |
| Plank door, shut or locked                    | 1 min         | Axe              |
| Plank panel                                   | 1 min 30 s    | Axe              |
| Plank door, barred from inside                | 2 min         | Axe              |
| Timber post, beam or roof frame; log section  | 3 min         | Axe              |
| Iron-bound door, shut or locked               | 4 min         | Axe              |
| Iron-bound door, barred from inside           | 5 min         | Axe              |
| Stone or brick wall section                   | 5 min         | Hammer or pick   |
| Stone or brick pier or arch section           | 8 min         | Hammer or pick   |

The [full list](../../worlds/base/construction.md#breaking-and-noise) covers every kind of part. Times are real time at normal speed, where one real second is one minute on the world's clock. All are starting values to playtest.

Four things change the time. Multiply them together.

| Change                       | Rule                                                                                              | Bundled world                                 |
| ---------------------------- | ------------------------------------------------------------------------------------------------- | --------------------------------------------- |
| Two people on one part       | Faster, but not twice as fast. A third person can't work on that part. They can start on another. | Two thirds of the time                        |
| Wrong tool, or a weapon      | Slower. A weapon used this way wears.                                                             | Twice as long                                 |
| Bare hands                   | Only on the softest materials.                                                                    | Cloth, thatch and wattle, three times as long |
| Arrows, thrown stones, bites | No effect on a building.                                                                          | None                                          |

Siege engines need design with campaigns ([CON-N10](README.md#needs-design)).

**Worked times, bundled world**

| What happens                                                                                     | Sum                                                              | Time                           |
| ------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------- | ------------------------------ |
| One person cuts through a wattle panel with an axe                                               | 45 s                                                             | **45 s**                       |
| Two people with axes force a barred plank door                                                   | 2 min × ⅔                                                        | **1 min 20 s**                 |
| One person cuts the timber post that alone holds up the corner of a porch                        | 3 min                                                            | **3 min**                      |
| Two people cut that same post                                                                    | 3 min × ⅔                                                        | **2 min**                      |
| One person tears through a wattle panel with bare hands                                          | 45 s × 3                                                         | **2 min 15 s**                 |
| One person hacks at a shut plank door with a sword                                               | 1 min × 2                                                        | **2 min**, and the sword wears |
| Two people attack a stone pier with axes                                                         | 8 min × 2 × ⅔                                                    | **10 min 40 s**                |
| Someone cuts at a wattle panel for 15 s and leaves. Next day another person finishes it by hand. | 15 of 45 s is a third. The other two thirds take ⅔ × 2 min 15 s. | **1 min 30 s** more            |

**A house is as hard to enter as its easiest part.** The [example cottage](parts-and-materials.md#the-example-cottage) measures 5 x 4 m and has wattle walls. Barring its door raises the door to 2 minutes, but the wall beside it still gives in 45 seconds. Its barred shutter gives in 30 seconds, and a person can climb through a window opening of at least 0.5 by 0.6 m. A smaller window, plank walls or a stone ground floor changes the answer.

**How a world should choose its times.** Someone who hears the work from as far away as it carries should be able to arrive before there is a hole big enough to walk through. In the bundled world breaking wood is meant to be noticed 60 m away. An [ordinary walker](../../worlds/base/navigation.md#ground-travel-and-map-sharing) covers that in about 9 real seconds. A wattle panel lasts 45 seconds against one person and 30 against two. That leaves roughly 20 to 35 seconds to wake, understand and decide.

## Noise and who reacts

Breaking is noisy. Fitting parts is noisy too, but less so.

|                                               | Bundled world                 |
| --------------------------------------------- | ----------------------------- |
| Breaking wood, outdoors by day                | Can be noticed to about 60 m  |
| Breaking stone, outdoors by day               | Can be noticed to about 100 m |
| People asleep in the same building            | Wake                          |
| People asleep in other buildings within range | May wake                      |

**This isn't true yet.** Two changes are needed elsewhere first ([CON-N18](README.md#needs-design)). Today [no sound wakes a sleeper](../../worlds/base/sleep.md#interaction-and-pending-replies). The [sounds of blows](../../worlds/base/physical-sound.md#other-selected-producers) aren't installed, and as designed a blow on wood would be no louder than talking. The [hearing](../../hearing-and-speech.md) and sleep pages own those rules. Until they change, noise protects nobody.

**People react for themselves, and no player has to be there.** This works the same way whether the owner is in the world or not.

| Who                                 | What they may do                                                                                 |
| ----------------------------------- | ------------------------------------------------------------------------------------------------ |
| An NPC who lives there              | Wake, then shout, hide, resist, talk, flee or let the person be                                  |
| A player's character who is at home | [Defend it](#your-character-defends-your-home) without being told, also while the player is away |
| An NPC neighbor who hears it        | Look out, shout, fetch help, come over, hide, or do nothing                                      |
| A guard or night watch              | Whatever their job and orders lead them to do. They exist only where a town has them.            |
| Someone out of range                | Nothing. They don't know.                                                                        |

Each NPC decides from their own character and what they know. A frightened neighbor may stay in bed. Help is likely among people who care about you. It is never guaranteed. [How NPCs decide](npc-builders.md#break-ins).

## Your character defends your home

**Anyone can break in. If your character is inside when it happens, they defend the home without being told.** The project owner chose this on December 25, 2026, when asked whether a lone home should get more protection. It adds no hidden shield and no limit on damage. What protects the house is the person in it.

This is about **players' characters** inside a building they [live in](rooms-and-living.md#home) or look after. A visitor's character doesn't do it. NPCs [decide for themselves](#noise-and-who-reacts).

| Where your character is                       | What happens when a break-in starts                                                                                                           |
| --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Inside, and you're playing                    | They wake if they were asleep. You're in charge. If you give no order for 5 real seconds, they start defending. Any order takes over at once. |
| Inside, and you're out of the world           | They come back where they left and defend.                                                                                                    |
| Somewhere else, whether you're playing or not | Nothing. Nobody is fetched home from the road. Residents and neighbors react as described above.                                              |

So it matters where you leave the world. Someone who goes to bed at home guards it. Someone who leaves from an inn doesn't.

**What they do.** The numbers are the bundled world's.

1. **Get up.** They wake at the first blow on any part except cloth or hide. They are on their feet 4 seconds later, where they left or at the nearest free spot inside the building.
2. **Warn once.** They shout something like "Get away from my house!" Neighbors may hear it.
3. **Wait inside, by the part being struck.** They don't unbar, unlock or open anything. They go outside only through an opening that is already there.
4. **Fight, if the intruder goes on after the warning and can be reached.** They use the weapon they last held, or bare hands if they no longer have it. The ordinary rules for blows, tiredness and injury apply. They are no stronger and see no better than when you play them.
5. **Stop when the intruder stops.** Someone who runs, or steps back and leaves the building alone, is let go. The character never goes farther than 10 m from the building and never strikes someone who is down.
6. **Go back to rest.** Once the [break-in](#protection-settings) is over and no intruder is on their feet inside, a character whose player is away returns to where they left and fades out of the world again.

**After a break-in they sleep lightly.** Until the hole is closed, anyone without a right to enter who comes in through it wakes them too. For the rules in this section, coming in that way counts as a blow: it starts a break-in, or keeps one going. Otherwise a thief could break a wall one night and stroll in the next.

**Who they fight.** An intruder is someone the character sees doing one of these:

- striking a part of the building without a right to take it down;
- coming in through a hole that a break-in made, without a right to enter;
- hurting a person inside, or taking goods out, during the break-in.

They leave everyone else alone: caretakers, people who live there, invited guests, and anyone who comes close without touching the building. They also leave alone someone [forcing a way out](#building-used-to-harm-others), or forcing a part that closes a [kept-clear place](#building-used-to-harm-others). They can't tell a stranger who means to help from a thief, so they warn first and the stranger can step back.

**What they never do on their own:** say more than the warning, make a promise or a trade, open a door, hand anything over, move goods, repair or chase. Those choices are yours.

**What can happen to them.** While you're playing, everything that can happen in any fight. While you're out of the world, a character defending the home:

- can be hurt, and can be knocked down;
- can't be killed, and nobody can take anything they carry;
- grows no hungrier, thirstier or more tired than when you left;
- is out of the fight once they are down. They fade over the ordinary five real seconds and don't get up again during that break-in.

You return with the injuries from the fight and at least a quarter of your full health. If you return while it is still going on, your character carries on until your first order. The ordinary risks apply from that order, or 5 real seconds after you return if that is sooner. So nobody can come back, sit still and stay safe from being killed.

This is a real change. Today [nothing can hurt a character whose player has left the world](../../worlds/base/lifecycle-and-protection.md#human-logout-and-return). The project owner decided on December 25, 2026 what an absent player's character risks: they can be hurt or knocked down, and never killed or robbed ([CON-Q07](README.md#answered-questions)). The numbers in this section are starting values to playtest.

**What you're told.** Before you leave the world inside your home: "If someone breaks in, you'll wake and defend this home, even while you're away. You can be hurt, but not killed." You can turn that off as you leave. Then your character stays out of it and nothing can touch them. When you return, you learn what your character went through: where, when, how it ended, and who it was if your character knew the face. That is your character's own memory. The game adds nothing to it.

**Under other [protection settings](#protection-settings).** A character who defends without their player still counts as away, so **One way in** keeps its limit. Where blows do nothing, there is no break-in and nobody gets up. A world may also decide that characters defend only while their player is there ([What each world chooses](world-settings.md#what-each-world-chooses)).

How a character fights without their player, and how that stays fair to both sides, needs design together with combat: [CON-N21](README.md#needs-design).

### How that could be abused

| The abuse                                                     | What answers it                                                                                                                                                                                                          |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Strike a wall only to drag an absent player into a fight      | The character can't be killed or robbed, and goes down at most once in each break-in. The attacker gains nothing by it and may be the one who ends up on the ground.                                                     |
| Come back night after night                                   | Each time is a new break-in, with its own time, noise and evidence. The character starts each one with the health they have, never less than a quarter. A player who has had enough of it can turn it off as they leave. |
| Leave the world during a losing fight, so as not to be killed | The ordinary five-second fade comes first. A character doesn't come back for a break-in that was already under way when their player left.                                                                               |
| Lure the character away from the house                        | They turn back at 10 m.                                                                                                                                                                                                  |
| Fill a house with the characters of absent friends            | Only people who live there or look after it defend it. A house where ten people really sleep is meant to be hard to rob.                                                                                                 |
| Get in quietly, so that nobody wakes                          | It works. See the next section.                                                                                                                                                                                          |

## Quiet ways in

Someone can get in without the noise of breaking wood. That wakes nobody, so no character gets up to defend, except when someone comes in through [a hole left by a break-in](#your-character-defends-your-home). Each way has its own limit.

| Way in                                               | Its limit                                                                                                                                                 |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A door that isn't locked or barred                   | It simply opens. A bar can only be set from inside, so an empty house needs a [lock](rooms-and-living.md#doors-bars-locks-and-keys).                      |
| A window that is open, or whose shutter isn't barred | It must be big enough to climb through and within reach. A shutter that isn't barred opens by hand from outside. A barred one has to be forced.           |
| A stolen or lent key                                 | It opens only the lock it fits. It doesn't lift a bar. The lock can be changed.                                                                           |
| Slitting cloth                                       | It works only on cloth and hide, and leaves a cut anyone can see.                                                                                         |
| Picking a lock                                       | Only a simple lock, by someone with the skill. How this works needs design: [CON-N14](README.md#needs-design).                                            |
| Being let in                                         | Someone inside has to choose to open the door. They may remember who asked.                                                                               |
| Hiding inside, to open the door later                | It works only until somebody looks. Leaving the world there doesn't help: someone with no right to stay [returns outside](#building-used-to-harm-others). |

## What a break-in does not give

Suppose Corin breaks through Mara's wall and stands in the kitchen. Corin can walk around, sit down, talk, open what opens and take what they can carry. Breaking in gives Corin none of the following.

| Not gained                 | What that means                                                                                                                         |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| Looking after the building | Mara is still its [caretaker](homes-and-settlements.md#caretakers-and-rights). Corin gets no rights over it.                            |
| Building there             | Corin can't fit parts in it, onto it or, in the bundled world, within 1 m of it. They can't wall up the hole behind them or add a room. |
| The locks                  | Corin can't swap a lock, because a lock is a part. Mara's key still works.                                                              |
| A claim                    | Corin may say the house is theirs. Saying so changes nothing about the building.                                                        |
| A stronghold               | Corin can drop the bar across the door. Mara can still take down any part at building pace: a few seconds instead of the breaking time. |

**Careful taking down is for caretakers and people they allow.** They know how the building comes apart. Anyone else has to force each part, with the full time and noise, even if they only want the timber.

The rules against building there and against careful taking down have no cause inside the world. The first also tells a stranger that somebody looks after the place, which they might not have known. Both are stated openly to everyone as rules of that world. The project owner accepted them on December 25, 2026 ([CON-Q04](README.md#answered-questions)).

## Evidence

A break-in leaves real things behind:

- broken pieces where the part stood, and the open way in;
- tool marks on Damaged and Nearly broken parts, until someone repairs them;
- dug earth, and footprints in worlds that keep them;
- missing things;
- people who saw or heard something.

**No message names a culprit.** Nobody gets a notice saying "Corin attacked your home."

A caretaker who can see the place again may ask **"What changed here?"** It answers with which parts changed, roughly when, and what the marks suggest:

> One wall panel, north side. Forced with an axe, from outside, some time last night.

It also lists parts that were harmed and have since been mended, because the new reed or fresh daub shows. Mending a door after a failed break-in hides the tool marks, not the fact.

It doesn't list missing goods. Mara finds those by looking. It also never says who did it. That comes only from people who recognized them, and those people can be mistaken or lie. A character who [defended the home](#your-character-defends-your-home) is one of them.

**Word to an absent owner.** A resident or neighbor who noticed, and who cares, can tell Mara when they next meet or send word by any means the world has. Whether a message may reach a player outside the game needs design ([CON-N09](README.md#needs-design)).

**Putting it right.** After Mara has seen the damage or been told of it, the broken part shows as an outline in the building's plan. [Rebuild as it was](changing-and-repairing.md#rebuild-as-it-was) fits it again. If the pieces are still there, one wattle panel needs only a quarter of its materials fresh.

## When the owner is away

Here is the same break-in told three times, in the bundled world. The house, tool and intruder are the same, and Mara is out of the world each time. What people choose is one possible outcome. The strokes, distances and times follow the rules above, and the story assumes the sound and waking changes in CON-N18 have been made.

### In a village, with Ada at home

Mara left the world on a journey, so Mara's character isn't home. Ada, an NPC who shares the cottage, has barred the door and the shutter. Tavin sleeps 25 m away, Bram 50 m away. Corin has an axe.

| Real time | World clock | What happens                                                                                                                                                             |
| --------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Before    | 00:50       | Corin looks the house over. The barred door would take 2 minutes. The shutter would take 30 seconds, but it faces Tavin's house. Corin picks a wattle panel at the back. |
| 0 s       | 01:00       | First stroke. The panel is Damaged. Ada, asleep inside, wakes. Tavin and Bram are within 60 m, so each may wake.                                                         |
| 4 s       | 01:04       | Ada lights a lamp and shouts for help.                                                                                                                                   |
| 10 s      | 01:10       | Tavin takes a lantern and goes out. The walk takes about 4 seconds. Bram opens the door at home, looks out, and stays there.                                             |
| 14 s      | 01:14       | Tavin comes round the corner. The lantern shows Corin's face, and Tavin knows it.                                                                                        |
| 15 s      | 01:15       | Corin stops and runs. A third of the work is done. The panel is Damaged but whole: nobody can get through, and it still keeps out the weather.                           |

Mara needs an eighth of one panel's materials for the repair. Nothing is stolen. Tavin can say who it was, or keep quiet.

It could have gone worse. If Corin had kept going, the panel would have been Nearly broken at 34 seconds and Broken at 45, with Ada and Tavin both standing there. If Ada had hidden, and Tavin and Bram had slept or stayed in bed, Corin would have had the house to themselves.

### Alone in the hills, with Mara's character at home

This time nobody shares the cottage, and the nearest person sleeps 400 m away. Mara barred the door and the shutter, lay down and left the world from bed. Both bars are still in place.

| Real time | World clock | What happens                                                                                                         |
| --------- | ----------- | -------------------------------------------------------------------------------------------------------------------- |
| 0 s       | 01:00       | First stroke on the back panel. Mara's character wakes. Until now Corin had no way to know whether anyone was there. |
| 4 s       | 01:04       | Mara's character is up and shouts. Nobody else is near enough to hear.                                               |
| 5 s       | 01:05       | Corin can run or go on. Here Corin goes on. Mara's character waits behind the panel with the axe they last held.     |
| 45 s      | 01:45       | The panel breaks. Corin comes at the gap, and Mara's character strikes.                                              |

From here it is an ordinary fight, and it can end either way.

- **Corin runs.** Mara's character goes no farther than 10 m after them and lets them go. Ten minutes after the last blow on the house, the character lies down and leaves the world again. Nothing is gone. Mara has one panel to replace.
- **Mara's character is knocked down.** Five seconds later they have faded out of the world, with everything they carry. From then on Corin has the house to themselves, as in the next telling. Mara returns hurt but on their feet.

Either way Mara learns what the character saw. If they knew Corin's face, that includes who it was.

### Alone in the hills, with nobody home

Now Mara locked the door, walked to the village and left the world from the inn. The shutter is barred from inside.

| Real time | World clock        | What happens                                                                                                                                                                     |
| --------- | ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0 s       | 01:00              | First stroke. The sound fades out about 60 m away. Nobody is there to hear it.                                                                                                   |
| 34 s      | 01:34              | The panel is Nearly broken.                                                                                                                                                      |
| 45 s      | 01:45              | The panel breaks. The gap is as wide as the bay and as high as the wall. Three quarters of its materials lie beside it. Nothing falls.                                           |
| 1 min     | 02:00              | Corin is inside, opening the chest.                                                                                                                                              |
| Afterward | Until Corin leaves | Nothing hurries Corin. The nine other plain wall panels would take 9 × 45 s, or 6 minutes 45 seconds: about seven hours on the world's clock. Corin can also come back tomorrow. |

Mara returns unharmed. Nobody can hurt, move or rob a person who has left the world, unless their character gets up to defend a home, and Mara's was at the inn. The house had no such protection. Mara finds the hole, asks "What changed here?" and learns when, where and with what kind of tool. Nobody can say who.

### The honest difference

|                             | Village                                | Alone, with Mara's character at home                                         | Alone, with nobody home                                               |
| --------------------------- | -------------------------------------- | ---------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| Who can hear                | Ada, Tavin, Bram                       | Mara's character                                                             | Nobody                                                                |
| Time before someone answers | About 14 seconds in this telling       | About 4 seconds                                                              | No limit                                                              |
| Likely loss                 | One repair                             | One panel, if Mara's character holds. Otherwise the same as with nobody home | Whatever was inside, and as much of the house as Corin cares to break |
| Chance of learning who      | Good, if a witness knew them and tells | Good, if Mara's character knew the face                                      | Almost none                                                           |

**Noise, time and evidence protect a home only when somebody is near enough to notice.** A lone house has six defenses: your own character if you leave the world from inside, the time it takes, sturdier parts, not leaving treasures inside, "Rebuild as it was", and the choice to live near others. With nobody inside, none of these stops a patient person.

The project owner decided on December 25, 2026 that the bundled world stays open like this and that lone homes get no further protection ([CON-Q01](README.md#answered-questions)). Two things are still unproven and have to be tested in play: whether NPC neighbors protect homes well enough, and whether a character without their player puts up a fair fight.

## Protection settings

Each world chooses one of these. It covers harm to **parts of buildings**. Site work, fire, locks and taking goods are separate choices.

| Setting                      | What it allows                                                                                                                                                                                                                                                                                                                                                                                                  | When it applies                                                                                                                                                                                          |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Open** (the bundled world) | Anyone can break any part, by the rules on this page.                                                                                                                                                                                                                                                                                                                                                           | Whenever the world is running, from the first part fitted.                                                                                                                                               |
| **One way in**               | While everyone who counts is away, only one part in any 24 real hours can be forced past Damaged. Every other part stops at Damaged. The one part can't be load-bearing, meaning that something else would fall if it broke now. A door or shutter that hangs in the part doesn't count. The limit belongs to the building, however many people attack it. While any of them is not away, the building is open. | Starts when the last of them goes away. If a break-in is under way, it starts once the wait below is over. Ends when any of them returns. The 24 hours run from the moment that part passed Damaged.     |
| **Safe while away**          | While everyone who counts is away, nobody can harm any part. Otherwise the building is open.                                                                                                                                                                                                                                                                                                                    | Starts after the last of them has been away for a set time, never during a break-in or within the same time after one. In the bundled world's numbers that is 10 minutes. Ends when any of them returns. |
| **Caretakers only**          | Only caretakers and people they let take parts down can break a part. Anyone else's blows do nothing.                                                                                                                                                                                                                                                                                                           | Always.                                                                                                                                                                                                  |
| **No damage**                | Blows never harm a part, whoever strikes. Caretakers change the building by taking it down.                                                                                                                                                                                                                                                                                                                     | Always.                                                                                                                                                                                                  |

**Who counts, and what "away" means.** The people who count are those who look after the building or [live there](rooms-and-living.md#home). Living there takes a caretaker's agreement and regular sleep, so an intruder or a one-night guest never counts.

- **If any of them is a player, only the players count.** A player is away when out of the world. A player on a journey is not away.
- **An NPC who shares a player's home never cancels its protection.** They can still wake, shout and fetch help. The same goes for a player's character who [defends the home](#your-character-defends-your-home) while their player is away. If they counted, players would have a reason to send NPCs away before leaving, and this game wants people to live together.
- **If they are all NPCs,** the building is protected while every one of them is too far off to hear it being broken. NPCs never leave the world, so there is no other way for them to be away.

A **break-in** lasts from the first blow by someone with no right to take the building down until no such blow has landed for the wait above, 10 minutes in the bundled world's numbers. These minutes count only while the world is running.

**Under every setting:**

- A caretaker can always change their own building, within the rules for [shared walls](homes-and-settlements.md#neighbors) and [kept-clear places](#building-used-to-harm-others).
- Anyone can force a part that closes a [kept-clear place](#building-used-to-harm-others), or that leaves somebody with no way out at all, in its ordinary time. The person shut in has the [quicker escape](#building-used-to-harm-others).
- A locked or barred door still counts as a way out, because the person inside can force it. So nobody outside can use a person indoors as a reason to break into a protected house.
- No blows land while the world is paused or stopped.
- The setting is shown before someone joins and again before they fit their first part. In the bundled world it reads: "Buildings here can be damaged while this world is running, even while you are away."
- A change of setting is [announced ahead of time](world-settings.md#changing-a-worlds-rules) and never makes a standing building fall. A looser setting reaches a building only once one of its caretakers has been told, or after 90 real days.

### How each could be abused

| Setting                     | The abuse                                                                        | What stops it, and what doesn't                                                                                                                                                                                            |
| --------------------------- | -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Open                        | Attack while the owner is away.                                                  | Nothing forbids it. If they left the world inside, [their character defends it](#your-character-defends-your-home). Otherwise only time, noise, people, evidence and rebuilding answer it.                                 |
| One way in                  | Bring more people, new characters or a second group.                             | The limit is counted on the building, so extra attackers gain nothing.                                                                                                                                                     |
| One way in                  | Join a whole street into one building, so that one opening a day covers it all.  | It needs the same caretakers for every house, and each of them could then take any of it down. Few people would agree to that.                                                                                             |
| One way in                  | Take every other part to Damaged.                                                | Allowed. Each part still holds, keeps out the weather and costs an eighth of its materials to mend. Whether to cap this too is worth testing in the first world that uses this setting.                                    |
| One way in                  | Break one part today and another tomorrow.                                       | This works, slowly. The owner has a day to notice, repair or ask for help, and nothing load-bearing goes.                                                                                                                  |
| One way in                  | A friend breaks a part first, to use up the day.                                 | The hole is real, and anyone can walk in through it. It buys one day, costs materials, and has to be done again every real day.                                                                                            |
| One way in, Safe while away | Leave the world in the middle of an attack to become safe.                       | Neither setting starts during a break-in or during the wait after it.                                                                                                                                                      |
| One way in, Safe while away | A friend stages an attack to earn safety.                                        | An attack only delays protection. It never starts it.                                                                                                                                                                      |
| Safe while away             | An attacker lands a blow now and then so that protection never starts.           | This works only while they are really there, making noise. Each blow restarts the wait.                                                                                                                                    |
| Safe while away             | Make an unused second account the only caretaker, so the house is always "away". | Players who live there count too, so the builder must give up looking after it and sleep somewhere else. What remains is a store that is hard to break but still open to anyone with a key, and its goods are not covered. |
| Caretakers only, No damage  | Wall people in, or close a road with parts nobody can break.                     | The way-out check and kept-clear places refuse those walls. If one stands anyway, anyone can force it.                                                                                                                     |
| Caretakers only, No damage  | Attack people from inside a building nobody can break.                           | The setting protects parts, not people. Whoever can shoot or strike out through an opening can be shot or struck through it.                                                                                               |

## Fire

Fire comes in a later stage. The [heat and materials design](../../projects/heat-and-materials-feature-spec.md) will decide when things catch, how fire passes on, how it is put out and what remains ([CON-N01](README.md#needs-design)). Construction gives it the real parts of a building. When a part burns through, the ordinary [support rules](support-and-collapse.md#when-support-is-lost) apply.

This feature asks six things of that design:

- Stone, brick, earth and tile don't feed a fire.
- A gap between buildings matters.
- Anyone may help put a fire out, whoever looks after the building.
- One hearth accident can cost a roof, not a town.
- A charred part doesn't come back as clean timber.
- Who lit a fire is a fact of what happened. It isn't announced.

## Building used to harm others

People will try to use walls, holes and rights against each other. Each row gives the attempt and the rule that answers it. The rules marked † have no cause inside the world. They are [stated rules](world-settings.md#the-three-stated-rules) of the bundled world, accepted by the project owner on December 25, 2026.

**Getting out is always possible.**

- If a door shuts you in, you can open it. A bar on your side lifts. A lock without its key, or a bar on the far side, can be forced in that door's ordinary time, even with bare hands.
- If you have no way out at all, not even a locked door, the weakest part around you gives way to you. In the bundled world that takes at most 60 seconds, whatever it is made of, even by hand.
- While you are out of the world you take up no space, except while your character [defends a home](#your-character-defends-your-home). Nobody can find you, and people may build, dig or take things down where you were. You return where you left. If something now stands there, or the space has been closed with no way out, you appear at the nearest free spot outside it.
- You return inside a building that someone else looks after only if you [live there](rooms-and-living.md#home), hold a right or a key to it, or were told by a caretaker or someone who lives there that you may stay. Otherwise you appear at the nearest free spot outside it.

| How it could harm                                                                                      | The rule that answers it                                                                                                                                                                                                                                                                                                                                                                                                                |
| ------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Walling in** a sleeping, away or unwary person                                                       | The [way-out check](building-work.md#a-way-out) refuses the closing part, whether or not anyone is inside. The escape rules above cover whatever gets past it.                                                                                                                                                                                                                                                                          |
| **Searching** for a hidden person with "Seal it off"                                                   | The builder must first have looked over the whole space. A person, an animal and any object they haven't seen all give the same answer: "Something's in the way." It can tell a thorough searcher that something was missed, never what.                                                                                                                                                                                                |
| **Holding someone prisoner** behind a locked door                                                      | They can force the door from inside.                                                                                                                                                                                                                                                                                                                                                                                                    |
| **Closing off** a road, shared door, spring, shared fire, grave or arrival place                       | † These are **kept-clear places**. The plan refuses to close the last way through. In the bundled world a main road keeps a way 3 m wide and 3.5 m high. A gateway across it stands open to the sky, or has its beam or arch above that height. A gate in it must be one that anyone can open.                                                                                                                                          |
| **Taking away the only crossing**                                                                      | † A bridge is kept clear when a main road runs over it, or when it is the only way to someone else's home that was there before the bridge. Building a hut beyond somebody's bridge gives no say over it. The last way across can't be taken down carefully or dug away until another stands. Repairing it and swapping its parts are fine. Force still works, with its time and noise. A plank over your own ditch is yours to remove. |
| **Blocking a home's door** from outside                                                                | † Each lived-in building keeps one clear way to open ground, 1.5 m wide in the bundled world.                                                                                                                                                                                                                                                                                                                                           |
| **Building onto or against** someone's home, or putting a ladder or platform on it                     | † No new parts resting on, joined to or, in the bundled world, within 1 m of a building someone else looks after, unless a caretaker agrees. Beside [a fence or loose posts](homes-and-settlements.md#neighbors) the 1 m doesn't apply. The message says "Someone looks after this building. Ask them first." It never says who.                                                                                                        |
| **Using that rule** to stop people helping                                                             | Anyone may prop a sagging part, repair a Damaged or Nearly broken part, put out a fire or clear rubble.                                                                                                                                                                                                                                                                                                                                 |
| **Sealing yourself in** after a break-in, or moving in behind someone's walls                          | † The same rule. An intruder can't fit parts there.                                                                                                                                                                                                                                                                                                                                                                                     |
| **Stripping a house quietly** under the name of careful work                                           | † Only caretakers and people they allow can take parts down at building pace.                                                                                                                                                                                                                                                                                                                                                           |
| **Holding land** with posts, fences or loose floors                                                    | Building never claims land. Small leftovers become [unkept](homes-and-settlements.md#unkept-buildings), and then anyone may clear them. Fences and posts keep nobody 1 m away. A ring of tall walls still does, at the cost of building it.                                                                                                                                                                                             |
| **Fencing off** trees, stone or water that others need                                                 | Shared resource spots marked by the world are kept clear.† Things grow back there whatever fence stands around them.                                                                                                                                                                                                                                                                                                                    |
| **Digging the ground** from under a building                                                           | Ground that a standing part rests on [can't be dug away](site-work.md#digging-near-buildings) by anyone.                                                                                                                                                                                                                                                                                                                                |
| **Digging a trap** around a house or across a path                                                     | A ditch is there for anyone to see. In the bundled world a person can climb out of [any hole](site-work.md#what-happens-when), by cutting a step if it is deep.                                                                                                                                                                                                                                                                         |
| **Piling goods or soil** against a home                                                                | Soil can't be piled where it closes someone's way out, or [too near a building](site-work.md#digging-near-buildings) someone else looks after.† Goods can be moved by anyone who can reach them. If neither helps, the escape rules apply.                                                                                                                                                                                              |
| **Dropping a roof** on someone                                                                         | Cutting a timber post takes 3 minutes in the bundled world. The parts above creak and sag before they fall, which wakes a sleeper. A heavy part can [hurt someone badly but never kills or traps them](support-and-collapse.md#people-under-a-collapse). The fall, and any injury, counts as the act of whoever caused it.                                                                                                              |
| **Bringing down a floor** with someone on it                                                           | Taking it down waits, then stops, while anyone is on it. If a floor no more than 1.5 m above the ground is broken by force, whoever is on it comes down unhurt. There is no rule yet for a higher one, so walkable upper floors wait for it ([CON-N19](README.md#needs-design)).                                                                                                                                                        |
| **Striking through a wall** at someone behind it                                                       | The wall takes the blow.                                                                                                                                                                                                                                                                                                                                                                                                                |
| **Tricking an NPC or animal** into breaking something                                                  | The event keeps both facts: who struck, and who led them there. People know only what they saw.                                                                                                                                                                                                                                                                                                                                         |
| **A false friend** with rights                                                                         | [Rights](homes-and-settlements.md#caretakers-and-rights) are given one at a time and end the moment you take them back. The building remembers who fitted and took down what.                                                                                                                                                                                                                                                           |
| **Wrecking for spite**                                                                                 | Most of the material stays, "Rebuild as it was" puts it back, and there is no reward for wrecking. In an Open world it can still happen.                                                                                                                                                                                                                                                                                                |
| **Endless small damage** to wear someone out                                                           | Each blow makes noise and leaves marks. "What changed here?" groups one incident into one answer, so ten blows don't make ten reports.                                                                                                                                                                                                                                                                                                  |
| **Laying blame** with a name that looks like a game message                                            | The game never announces culprits, so there is no such message to imitate. Names follow ordinary moderation.                                                                                                                                                                                                                                                                                                                            |
| **Leaving the world** in someone's doorway, on their floor or in their storeroom                       | A person who is out of the world takes up no space and blocks no work. They return inside someone else's building only if they may stay there.                                                                                                                                                                                                                                                                                          |
| **Harming a person who is away**                                                                       | They can't be hurt, moved, robbed or walled in. The one exception is a character who [gets up to defend their home](#your-character-defends-your-home). They can be hurt, but not killed or robbed.                                                                                                                                                                                                                                     |
| **Leaving the world, a new character or a second account** used to start, dodge or multiply protection | Limits are counted on the building, and [no setting](#how-each-could-be-abused) starts by leaving during an attack.                                                                                                                                                                                                                                                                                                                     |
| **Attacking after a restart**                                                                          | Damage, the day's limit and the waiting time are all saved.                                                                                                                                                                                                                                                                                                                                                                             |
| **Filling a place** with parts so others can't build                                                   | One builder [can't use up everyone's room](homes-and-settlements.md#how-much-can-be-built).                                                                                                                                                                                                                                                                                                                                             |
| **Offensive shapes or names**                                                                          | Reporting and moderators, outside this feature.                                                                                                                                                                                                                                                                                                                                                                                         |
| **Taking someone's light or view**                                                                     | Nothing forbids it beyond the 1 m rule.† Nobody has a right to a view.                                                                                                                                                                                                                                                                                                                                                                  |

## What happens when

| Situation                                                                            | What happens                                                                                                                                                                                                                                                                         |
| ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| The owner returns to the world during a break-in.                                    | They appear where they left, or at the nearest free spot outside if that place is taken. If their character is already defending, they take over where the character stands. Work on the part continues unless someone stops it. Any limit that applied because they were away ends. |
| The owner leaves the world during a break-in.                                        | They fade for the ordinary [five real seconds](../../worlds/base/lifecycle-and-protection.md#human-logout-and-return), during which they can be hurt. The break-in goes on. No protection starts, and their character doesn't come back to defend during this break-in.              |
| Several players' characters are asleep in the house.                                 | Each one who lives there or looks after it gets up and defends by the same rules.                                                                                                                                                                                                    |
| A character is defending when the world restarts.                                    | They are still up, as hurt as they were. The break-in is over when 10 minutes of running time have passed without a blow.                                                                                                                                                            |
| The intruder is knocked down.                                                        | The character stops at once and doesn't touch or search them. What happens to someone who is down follows the ordinary [danger rules](../../worlds/base/player-danger.md#final-blow-confirmation). Only a player who is there can decide on a final blow.                            |
| The intruder talks, or offers a deal.                                                | The character doesn't answer. Talking is the player's choice.                                                                                                                                                                                                                        |
| The intruder is a friend of the player.                                              | The character warns once, like anyone else. If the friend goes on breaking the wall, they fight. A friend with a key doesn't need to break in.                                                                                                                                       |
| The world restarts halfway through.                                                  | The part is as harmed as it was. The attacker has to start striking again.                                                                                                                                                                                                           |
| Two attackers work on opposite sides of the house.                                   | Each part has its own damage and its own time. Under One way in, the first part to pass Damaged is the day's part, and the other stops at Damaged.                                                                                                                                   |
| Two people with different tools work on one part.                                    | Each works at three quarters of their own pace. Two right tools give two thirds of the time.                                                                                                                                                                                         |
| Someone repairs a part while it is being struck.                                     | Not possible. They can repair other parts, or stop the attacker first.                                                                                                                                                                                                               |
| A caretaker breaks their own wall.                                                   | Allowed under every setting except No damage. It takes the breaking time and leaves the usual share. Taking it down is quicker and returns everything.                                                                                                                               |
| A guest breaks in to rescue someone.                                                 | The same times, noise and evidence. The game doesn't judge the reason. People may.                                                                                                                                                                                                   |
| A caretaker is removed and attacks an hour later.                                    | They are treated like anyone else: full times, full noise. A key they kept still works until the lock is changed.                                                                                                                                                                    |
| The broken part held a chest, a bed or a sleeping person.                            | Goods land beside it, unharmed, and still belong to whoever they did. The noise wakes a sleeper. Coming down with a broken bed or floor from no more than 1.5 m hurts nobody. A heavy part falling on them [can](support-and-collapse.md#people-under-a-collapse).                   |
| The struck wall is shared by two homes.                                              | It is one part, so both homes now have a hole. A caretaker from either side may ask "What changed here?" and may put it back as it was.                                                                                                                                              |
| The house is half built.                                                             | Its fitted parts follow the same rules. Anyone can already walk through the gaps.                                                                                                                                                                                                    |
| Materials are lying at a building site.                                              | They are ordinary goods. No protection setting covers them.                                                                                                                                                                                                                          |
| The world changes from Open to a stricter setting while damage exists.               | Existing damage stays and can be repaired. A stricter setting applies from the announced moment, also to a break-in under way.                                                                                                                                                       |
| The attacker was masked.                                                             | "What changed here?" reports the same marks. A witness can describe only what they saw.                                                                                                                                                                                              |
| Everyone who saw it has died.                                                        | The marks and missing goods remain. Nobody living can name the person.                                                                                                                                                                                                               |
| Two people strike the last blow at the same moment.                                  | The part breaks once and leaves its materials once.                                                                                                                                                                                                                                  |
| The connection fails during a stroke.                                                | The stroke counted or it didn't, and it never counts twice. The part shows which when the player returns.                                                                                                                                                                            |
| The attacker breaks the wall panel that the door hangs in, not the door itself.      | The panel breaks in its own time. The door then comes down with it and lies beside it.                                                                                                                                                                                               |
| Someone breaks into an [unkept](homes-and-settlements.md#unkept-buildings) building. | No need to. Anyone may take an unkept building down at building pace.                                                                                                                                                                                                                |
| Nobody lives in a building, such as a shed or a mill.                                | Its caretakers are then the only people who count.                                                                                                                                                                                                                                   |
| Only the player's NPC housemate is home when a break-in starts.                      | Under One way in or Safe while away, the building keeps its protection, and the housemate can still react.                                                                                                                                                                           |

### Older rules this replaces

Only the [light camp](../../worlds/base/editable-shelters.md#damage-repair-and-material-recovery) can be built and damaged today. Once this page is delivered, it knowingly replaces these rules. Until then they stay in force.

| Light camp today                                           | This page                                                                                                                                                    |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Only registered camp barriers can be damaged.              | Every ordinary part can, within the world's protection setting.                                                                                              |
| Bare hands do nothing.                                     | They work slowly on cloth, thatch and wattle.                                                                                                                |
| A wattle wall falls in about 12 real seconds.              | 45 seconds for one person with the right tool.                                                                                                               |
| Breaking returns about a third of the materials.           | About three quarters.                                                                                                                                        |
| A part stays fully solid until it is destroyed.            | A Nearly broken part lets rain, light, sight and sound through as an open gap would, and still stops bodies. Sight, hearing and rain need this new rule too. |
| Players are warned with one fixed sentence about barriers. | The warning covers all buildings, as quoted under [protection settings](#protection-settings).                                                               |
