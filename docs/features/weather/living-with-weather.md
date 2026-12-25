# Living with weather

[Weather](README.md) · What weather does, what protects you and how NPCs respond. Numbers for the bundled world are in [Bundled-world weather](../../worlds/base/weather.md).

## Shelter

Cover is physical. Rain and snow fall straight down for every rule, and a roof keeps dry exactly what lies beneath it. Half under a roof means half as wet. A gap lets rain through. Walls alone keep nothing dry overhead. Trees give no reliable cover: they soften the look of rain and stop none of it.

Strong wind makes falling rain look slanted. It does not blow rain under a roof in the rules, so "I am under the roof" always means "I am dry". A roof also takes the edge off wind for the person standing under it.

The same measured cover protects people, clothing, supplies, open baskets and fires. A player never has to learn a second idea of shelter.

## Getting wet and drying off

A person has a **wetness** from dry to soaked. Rain reaching them raises it in proportion to how hard it falls and how much of it reaches them. Snow wets far more slowly. Wading wets a person too, and it is the same wetness, so a river crossing on a freezing day is a real decision.

They dry slowly in open air once nothing falls on them, and several times faster beside a lit fire. Supplies and cloth keep their existing [moisture rules](../../worlds/base/editable-shelters.md#rain-and-drying-for-the-first-scene) and respond to the same rain.

Being wet costs nothing by itself. It matters because wet people lose heat faster.

## Staying warm

One number describes how cold it is **for this person, here**: how the air feels to them. It starts from the air temperature and changes with things they can see and act on.

| What changes it   | Effect on how cold it feels                                                                                |
| ----------------- | ---------------------------------------------------------------------------------------------------------- |
| Wind              | Colder, more so in strong wind. A roof takes away most of this.                                            |
| Wet clothes       | Colder, up to a set amount when soaked.                                                                    |
| A lit fire nearby | Warmer, strongest beside it and fading over a few steps. Several fires do not add up. The best one counts. |

A person's **warmth** drifts toward what that feeling supports. It falls over several real minutes and recovers faster beside a fire, so a quick dash through the snow is free, and a long cold walk is not.

| State        | When                                         | What it does                                           |
| ------------ | -------------------------------------------- | ------------------------------------------------------ |
| Comfortable  | Ordinary days, mild nights, or beside a fire | Nothing.                                               |
| **Cold**     | Warmth has dropped below about half          | Energy drains faster and rest restores it more slowly. |
| **Freezing** | Warmth is nearly gone                        | The same, more strongly.                               |

**Cold never kills and never traps.** Cold stops draining energy while a small reserve remains, so it cannot by itself push anyone into exhaustion. Sleep always restores more energy than cold takes. Cold never touches health. A person who does nothing sensible ends up tired, uncomfortable and slow to recover until the weather or their choices improve.

Both states end only after warmth recovers a little past the point where they began, so they do not flicker. Anyone who can see a person can see that they are wet, cold or freezing.

These rules apply to people, whether a player or an NPC directs them. Animals keep their own fur and are unaffected. A dead body does not get cold. A sleeping person still gets wet, cold, dry and warm where they lie, so where to sleep matters.

**Example.** Wren walks an hour through steady rain at 12 °C and arrives soaked. In the evening breeze it feels close to freezing to her, and she slowly grows cold. She sits beside Tomas's fire. It feels warm at once, her clothes dry within a couple of real minutes, and the cold lifts before she has finished telling him about the walk. Had she only stood under his roof, she would have stopped getting wetter and lost most of the wind, and stayed cold much longer.

## Fires

Rain falling on an uncovered lit fire makes it burn through its fuel faster, up to several times as fast in a downpour. It can go out early, and it then behaves like any fire that ran out of fuel. Snow does the same more gently. A fire under a roof burns as usual. Inspecting a fire tells the player when weather is eating its fuel.

People can still light a fire in the rain. It will not last, and the game says why.

## Sound

Rain, wind and thunder make it harder to hear quiet things. Everyone's hearing is affected equally: footsteps, a whisper or a distant call can vanish under heavy rain, while a shout nearby still carries. Under a roof the rain is a little quieter. Someone moving through a storm is harder to hear, and so is the wolf.

Speech lost to weather was not heard. It appears in nobody's memory, and captions show exactly what the listener's character caught.

## Sight

Thick fog and heavy snow shorten how far characters can make things out. Heavy rain does so slightly. This applies to players, NPCs and animals alike and only ever reduces ordinary sight. A character who loses sight of something in the fog remembers where it last was, as with any lost sight.

What a player sees on screen agrees: fog on the screen is thick where the character's sight is short. Lowering graphics settings cannot reveal what the character cannot see.

## Snow and wet ground

Open ground turns white as snow settles, stays bare under roofs, and shows tracks where people walk. Fresh snow fills old tracks. A thaw leaves patches, then wet ground and puddles. None of this changes walking speed or the paths people can take.

Tracks are drawn for what a player has actually been shown moving. They are scenery. They reveal no hidden traveler and count as evidence for nobody.

## Lightning strikes

At the moment of a strike:

- Living people and animals **within a few steps** of the target who are not under a roof are hurt. The closest are hurt most. The harm always leaves them alive with a clear margin of health. Someone already below that margin takes no harm from the strike.
- Everyone who can see the place witnesses it. It is an ordinary event: people can be startled, remember it, mention it and mistake where it was. Every player hears the thunder. An NPC with no view of the place does not learn of it from the sound alone until [sounds other than speech](../../maintainers/weather.md#wx22--thunder-that-npcs-can-hear) reach characters.
- The target keeps a scorch mark for days. Trees stay standing. Nothing catches fire.

Moving a few steps from the crackling target before the bolt avoids all harm.

## How NPCs respond

NPCs live under the same rules with the same limits on what they know.

- **They notice.** An NPC who is out in it knows it is raining, windy, foggy, snowing or bitterly cold, whether they are under a roof, and whether they feel wet or cold. They do not know the forecast.
- **They look for shelter.** When weather is making someone wet or cold, going to nearby cover or a nearby lit fire becomes one of their ordinary choices. Feeling cold is a reason to reconsider what they are doing, the same way growing hunger is. They may still decide that finishing the work, guarding the camp or staying with a friend matters more.
- **They talk about it.** A storm, a bolt or a cold night is ordinary conversation material and an ordinary memory.
- **Weather alone does not make people think.** A drizzle starting does not interrupt every NPC in the world. Only a personal change such as growing cold, or a dramatic event such as a nearby strike, does. The world stays affordable to run and NPCs do not all comment on the first drop at once.

## Edge cases

| Situation                                                      | Result                                                                                                                              |
| -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Rain starts while someone is asleep in the open                | They get wet and may grow cold. Feeling cold does not force them awake. Their rest restores less.                                   |
| A roof is taken down during rain                               | What was beneath it starts getting wet from that moment.                                                                            |
| Someone walks in and out of cover                              | They are wetted in proportion to the time and extent of real exposure.                                                              |
| A strike's warning is running and the target's neighbors leave | The strike still happens at the announced place.                                                                                    |
| Lightning hurts someone who is asleep                          | They had no warning. The injury wakes them, as an attack would, and they learn what hurt them.                                      |
| Someone under a roof is near a strike's target                 | The roof protects them, so nothing tells them to move.                                                                              |
| Someone dies or leaves the world during a storm                | Weather stops affecting them. A returning person starts from the wetness and warmth they left with. A new life starts dry and warm. |
| A fire goes out because of rain while someone cooks            | Cooking follows its existing rule for a fire that goes out.                                                                         |
| Freezing and starving at once                                  | Each keeps its own rule. Cold still cannot take the last of someone's energy or any health.                                         |
| A world has weather and no people rules                        | Conditions, cover, supplies and fires still work. Nobody has wetness or warmth unless the world gives its bodies those qualities.   |

[Changing conditions](changing-conditions.md) · [Seeing and hearing weather](seeing-and-hearing.md)
