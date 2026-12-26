# Seeing and hearing weather

[Weather](README.md) · What the player sees, hears and reads. The visual direction is [Current direction](../../../art-direction/decisions.md#current-direction-at-a-glance).

The aim is a landscape that looks and sounds different in every condition and still reads clearly. A player should be able to turn the interface off and know, from picture and sound alone, whether it is about to rain, how hard it is raining, which way the wind blows, whether snow will stay and where the shelter is.

**The usual camera looks down and shows no sky.** Weather must be clear from the ground alone: the light, the shadows, what falls past the people, how the ground looks and how the plants move. A strike is seen from above, and a distant flash is seen as the land lighting up. The sky must be just as good for players who lower the camera.

## Sky and light

- **Clouds** grow, thicken, darken and travel with the wind. A clear day has scattered cloud. An overcast day has an unbroken ceiling. A storm has a dark, heavy base. Cloud never jumps between states.
- **Sunlight** weakens and softens as cloud covers it. Shadows fade under overcast and return with the sun. Colors cool and flatten under heavy cloud and warm again as it breaks.
- **Day and night still rule.** The sun, moon, dawn and dusk keep their [existing path](../../world-presentation.md#sun-path). Weather changes how much light gets through. An overcast noon is dimmer than a clear one and never as dark as night. A clear night over snow is brighter than a cloudy one.
- **A break in the rain** with a low sun shows a rainbow opposite the sun. It fades as the light, the rain or the angle goes.

## Rain, sleet and snow

- Rain is visible at every distance: single drops and streaks close by, moving sheets a little farther off, and hazy curtains over far hills. It gets denser with strength, and it slants with the wind.
- Drops land. They splash on open ground and roofs, ring on still water, and drip from roof edges for a while after the rain stops.
- **No rain or snow falls indoors.** Looking out from under a roof shows rain falling beyond the edge and dry ground beneath. Looking in from the rain shows a dry interior.
- Snow falls slowly in light air and drives sideways in a gale. Sleet mixes both.
- Precipitation belongs to the world. It does not stick to the camera, turn with it or pass through roofs when the camera rises.

## Wet and snowy surfaces

Developer asked for the marked (†) points on December 26, 2026, after playing the first build. They are targets and are [not built yet](../../maintainers/weather.md#realism).

- Rain darkens and glosses soil, stone, bark, timber, leaves and cloth, each in its own way. † Wet ground shows its grit: water shines in the low parts and high grains stay matt. Nothing wet looks like plastic or one smooth sheet. Hollows in open ground collect puddles that shine and ripple while rain falls. Surfaces dry gradually and puddles go last.
- Snow gathers most on what faces up: ground, branches, roofs, rocks and logs. It thickens from a dusting to a covering that softens small shapes. Melting starts in patches.
- † Sides hold some snow too: an uneven lip below a top edge, dust on ledges and rough parts, a bank at the foot, and a plastered face toward the wind after a blizzard. Steep faces hold far less than level ground, and places under a roof stay bare.
- † The ground itself has relief, pebbles, litter and grass, also on a dry day. It never reads as one flat color.
- Ground under a roof stays dry and bare. The edge between is visible.
- People and animals leave tracks in snow that match their actual movement. New snow fills them.
- People look wet when they are wet, and snow settles lightly on people standing in it.
- Mist hangs low, pools near water and hides distance before it hides feet.

## Wind

Grass, leaves, branches, smoke, flames, falling rain and snow, clouds and loose cloth all lean the same way and strengthen together. Gusts travel across a field. Still air is genuinely still.

## Lightning and thunder

- A **distant flash** lights clouds from within or shows a fork on the horizon, briefly brightening the land.
- A **strike** has three readable beats. The target crackles, sparks and glows for several seconds. A branching bolt joins cloud to target with a bright flash. A smoking scar remains: a strip of bark blown off the trunk to pale wood, with burnt ground around it. The smoke rises above the trees, so the place can be found from a distance.
- **Thunder follows the flash** by the time sound takes to travel. Close strikes crack at once. Distant ones roll in seconds later, lower and longer. Players can count the gap to judge distance, and it is accurate.

## Sound

Rain has a voice that changes with its strength and with what it lands on: open ground, water, a roof overhead. Wind rises from a murmur in the leaves to a roar. Snowfall quiets the world. Stepping under a roof changes the sound at once. Weather sound stays beneath speech, and a separate volume control lets a player set it.

## What the interface says

The game trusts the picture first. Words confirm and explain.

- The time display includes the current weather in a word or two with the temperature, such as "Steady rain, 11°".
- When the player's character is wet, cold or freezing, that appears with their other conditions. Its explanation says what it does and what helps.
- A notice appears once when a character starts to feel cold, and once when they are freezing. Routine weather changes produce no notices.
- Inspecting a fire in the rain says that rain is burning through its fuel.

Weather is never the only carrier of meaning in color alone, and the weather text is available to assistive reading with the rest of the time display.

## Comfort and accessibility

| Setting               | Result                                                                                                                                                                                                                                      |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Lightning flashes** | Full or soft. Soft replaces screen-brightening flashes with a gentle glow, and keeps bolts, warnings and thunder. Even at full, flashes stay below three in any second. The setting describes what it changes and makes no medical promise. |
| **Weather volume**    | Scales rain, wind and thunder separately from voices and other sound.                                                                                                                                                                       |
| **Reduce motion**     | Calms swaying, gusts, driving streaks and cloud movement. Rain and snow remain visible in a sparser, slower form because they carry information.                                                                                            |
| **Graphics quality**  | Reduces the number of drops, cloud detail and surface detail. Every quality level keeps the same weather, the same strength at a glance, dry interiors, snow cover, warnings and readable paths.                                            |

## When something is missing

If the client has no weather information, it keeps the last known sky and says nothing false. In a world without weather it shows an ordinary fair sky. If a sound or effect cannot load, the rest of the weather still works. A pause stops every moving part of the weather, including thunder already on its way, which arrives after play resumes.

## What demonstrates it

| Check                                                              | Passes when                                                                                                                   |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- |
| Same view at noon in fair, overcast, rain, storm, fog and snow     | Each is unmistakable at a glance and attractive as a picture                                                                  |
| Stand in a shelter doorway during heavy rain and look out, then in | Rain falls outside only. The dry edge is visible. The sound changes on crossing it                                            |
| Watch a storm arrive from clear sky without touching anything      | The player predicts rain before it falls                                                                                      |
| Two clients watch one storm                                        | Both report the same strikes at the same moments and places                                                                   |
| Turn on soft flashes and reduce motion                             | Weather still reads clearly. No bright full-screen flash. No strong sway                                                      |
| † Ramp, wall, boulder, target and trunk in deep snow               | No side is spotless, no edge is ruler-straight, and calm snow leaves most of a wall visible                                   |
| † A bare path at noon and under cloud, dry and wet                 | Grit and small stones show. Wet is darker than dry and shines only in places                                                  |
| Snowfall, tracks, thaw                                             | Ground whitens gradually, tracks appear and fill, bare patches return, wet ground remains                                     |
| Every quality level during heavy rain                              | Same meaning, no rain indoors, and frame time within the [recorded budget](../../projects/weather-tech-design.md#performance) |

[Changing conditions](changing-conditions.md) · [Living with weather](living-with-weather.md)
