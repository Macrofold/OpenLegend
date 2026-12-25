# Working with tools

[Destructible environment](README.md)

Cutting a tree, breaking a boulder, tearing down a wall and digging all use this way of working. The player can leave it to the character or take over.

## Steady work

**One click starts it, and it keeps going until the job is done.** The character walks into reach, takes a sensible stance and works at a normal pace. The player can look around, talk and plan. Moving, choosing **Stop**, being hurt or losing the tool ends the work at once.

Steady work is a complete way to play. It is never slowed down to push people towards aiming.

Before a job that takes a while, the game shows:

- What the job is and roughly how long it will take in game time.
- What it will give, as far as the character can judge.
- Anything that stands in the way, such as a weak tool.
- For something that falls, [where it will land](trees.md#where-it-falls).

**A job is one thing.** “Cut down this birch” ends when the birch is down. Trimming it is a second job. The player can ask for the whole sequence in one go: **Cut down and trim**, **Cut down and split into poles** or **Cut down and split for firewood**. The character then moves from step to step and stops at the first problem. One tree never needs more than one click.

**Several in a row.** The player can mark up to a [set number](../../limits/destructible-environment.md#nrd-l11--marked-jobs) of trees or stones to work through in order. The character finishes one before starting the next. If one is gone when they reach it, they skip it and say so. They never choose extra trees by themselves.

## Swings you aim

**Swing yourself** hands the tool to the player. Each press is one swing at the point the player is looking at.

- **Where you hit is where it's cut.** This is how a player shapes a notch or picks a crack in a boulder.
- **A clean hit does more work.** The best place to strike shows on the thing itself: the bright edge of a fresh cut, or a crack in the stone. Hitting it does more work than a steady swing. The world sets how much. In the bundled world a perfect run on a large tree takes about two-thirds of the steady time.
- **An ordinary hit is still good.** Hitting elsewhere in the cut does the same work as a steady swing. There is no penalty, no streak to lose and no timing bar.
- **A miss does nothing.** The tool meets whatever is there, or air.
- **The yield never changes.** Aiming saves time and gives control. It makes no extra wood or stone.

**Work swings don't hurt people.** If someone steps into the way, the character holds the swing. “Mara is too close.” Hitting a person takes the ordinary attack control. This keeps a crowded woodpile safe and keeps an attack a clear choice.

**Handing back.** **Keep working** returns to steady work at the current cut. If the player simply stops swinging, the character waits. They don't carry on alone, because the next swing might be the one that brings a tree down.

**Everything aiming can do has another way.** A player who can't aim, or doesn't want to, leaves it to the character, who keeps the tree clear of people and buildings. They can also say where it should land in a [typed request](../../worlds/base/typed-requests.md). Aimed marks can be made larger in the accessibility settings. Reduced motion removes camera shake without hiding the marks.

NPCs don't aim. They pick a side to notch, work steadily and follow the same times and yields.

## The right tool

Each material names the tools that work on it. A tool can be good, slow or useless for a job.

| A person has …           | What happens                                                                                        |
| ------------------------ | --------------------------------------------------------------------------------------------------- |
| A good tool              | Work goes at full speed.                                                                            |
| A poor but workable tool | The job is possible and slow. The time shown before starting is the real time.                      |
| A tool that can't do it  | The action says so and names what would work, if the character knows of it. Nothing is damaged.     |
| Several tools            | The character uses the best one in reach. The player can choose another.                            |
| No tool                  | Work that hands can do is offered: pulling seedlings, picking up stones, gathering fallen branches. |

**Nobody can be locked out.** Every world must have a path from bare hands to its basic tools using things found lying about. No tool may need something that only that tool can get. The bundled world's path is in its [profile](../../worlds/base/natural-resources.md#from-bare-hands-to-an-axe).

**Tools don't wear out** in this design. The tool's job is to open up new work, not to be a running cost.

**Better tools open up work before they speed it up.** An axe is worth making because it fells trees a cutting stone can't.

## Strength, skill and getting tired

Strength, skill, injury and hunger change how fast someone works, through the [existing work-rate rules](../../projects/authored-stats-feature-spec.md). They don't change what a tree contains. A weak character can still fell a big tree with a good axe. It takes longer.

## Working together

**Everyone's work adds up.** Two people cutting one tree finish in about half the time. Room to stand sets the limit: a young or grown tree has room for two people, and an old one has room for four.

Helping pays off in ways that suit a fixed amount of wood:

- **Speed.** The job is shorter for everyone.
- **Safety.** A helper can watch the landing strip, warn people off and stop the final cut.
- **Hauling.** More hands clear the trunk sooner.

Helping doesn't create more wood, and nobody's work can use up someone else's reward. The wood lies on the ground. Who takes it is up to the people there. A [promise or agreement](../goals-and-intentions/cooperation.md) can settle it beforehand.

**The notch decides the direction for everyone.** Someone who joins later sees where the tree will fall. They can help, or [cut a new notch](trees.md#the-notch-decides) in plain sight.

## Stopping and carrying on

Work can stop at any moment. The thing keeps exactly the damage it has.

| It stopped because …                      | What happens                                                                                                                                        |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| The player moved or chose Stop            | The cut stays. Choosing the job again carries on from there.                                                                                        |
| The worker was hurt                       | The same.                                                                                                                                           |
| The tool was dropped, taken or given away | The character looks for another tool in reach. If there is none, they stop and say why.                                                             |
| Someone else finished it                  | The character stops. They get no share by right, though people may well agree on one.                                                               |
| The player lost their connection          | The character stops cutting, under the ordinary [absence rules](../../worlds/base/lifecycle-and-protection.md). A tree already falling still falls. |
| The world was paused or shut down         | Everything waits. It resumes at the same point.                                                                                                     |

## The last cut

The cut that brings something down is special, because it can't be undone.

- **Steady work checks first.** Just before the last cut, the character looks at the place where the tree will land, and at the same for every tree it would bring down with it. If they see a person or a tame animal there, they stop and say so. They do the same for something they know belongs to someone, unless the player already agreed to hit it. “Mara is where the tree will land.” They carry on by themselves once it is clear. The player can also choose **Cut it anyway**.
- **Aimed swings don't stop you.** The strip turns to its warning state when the next good swing could finish the cut. If someone is in the strip, the strip shows that too. The choice is yours, and you made it knowing.
- **NPCs always check** and call out before the last cut. An NPC who means harm is acting on a [hostile choice](people-and-property.md#accidents-and-attacks), which has its own rules.

The check covers only what the character can see or already knows. Someone hidden behind a bush gets no warning from it, and no one learns they were there. They do hear the crack.
