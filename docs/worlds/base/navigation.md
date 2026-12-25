# Base-world navigation behavior

## Ground travel and map sharing

**Bundled tuning for [navigation](../../features/navigation/README.md).** Keep ordinary firm ground at the traveler's established pace. Start with the following provisional factors for an ordinary walker. A maintained road should earn its advantage without slowing familiar open ground. An authored stretch of difficult woodland can matter even if the visible trees are purely decorative. [Fallen trunks, crowns and heavy loads](natural-resources.md#moving) have their own planned speeds.

| Ground underfoot                        |     Relative speed | Consequence                                                           |
| --------------------------------------- | -----------------: | --------------------------------------------------------------------- |
| Maintained road                         |               1.15 | A modest detour can pay for itself.                                   |
| Firm ground, grass or ordinary dry deck |               1.00 | Reference pace.                                                       |
| Loose sand                              |               0.85 | Slower footing alone.                                                 |
| Rough woodland floor                    |               0.75 | A clear path through it can beat a straight cut.                      |
| Soft mud                                |               0.60 | Slow even where there is no standing water.                           |
| Passable wading ground                  |               0.50 | Report wading and assess actual supported exposure.                   |
| Deep or otherwise impassable water      | Impassable on foot | Existing blocked water stays blocked unless explicitly made fordable. |

Use the actual footing at each point. A dry road through woodland has the road rate. Where standing water requires wading, that condition replaces the underlying road rate until it recedes. A patch of damp road is neither automatically flooded nor impassable. Marsh can include firm islands, mud, wading ground and deep water. Show changes through readable ground, water and path detail and inspection where known. Preserve distinctions at lower visual detail. Different bodies or supported equipment can change access, effective speed or exposure. Other worlds can choose different consequences entirely.

At the [ordinary human pace](physical-sound.md) of 0.11 metres per game second, 30 m of road takes about 237 game seconds. A 22 m shortcut through rough woods takes about 267. The road saves about half a second of play at normal speed. Compare that difference with a longer journey before judging how useful roads feel.

Compare wading with going around under the [travel decision rules](../../features/navigation/travel.md#when-to-offer-a-choice). Wading adds one point of body wetness per game minute at full susceptibility, capped at 100. Apply it for time actually spent wading. An NPC may prefer to keep tinder dry. [Wetness alone](editable-shelters.md#rain-and-drying-for-the-first-scene) adds no damage or fire penalty.

Use **5.12 m square plots** from the landscape's fixed origin on each level. A qualifying observation teaches the observer the [whole applicable layout](../../features/navigation/geography.md). An understood reference in speech conveys the version the speaker knows. Group changes nobody learns until **10 game minutes** without another change to that plot or **one game hour** from its first outstanding change, whichever comes first. Start a new interval after capturing a changed state. No change means no new version. At [normal speed](time.md#clock-and-fallback-horizon) these intervals correspond to 10 and 60 seconds of play. A needed observation or current crossing takes effect immediately. These defaults are provisional. [Installation and travel clock](../../projects/ground-navigation-tech-design.md#install-the-world-rules) · [Alternatives](../../features/navigation/tradeoffs.md) · [Limits](../../limits/spatial.md#sp10)

## Native follow

The bundled world supplies the follow tuning in `packages/domain/src/worlds/base/navigation.ts`: default separation 3 world units, accepted separation 1.5–12 units, a 0.75-unit hold/resume margin, and replanning after at least 1 unit of observed target displacement with a 4-game-second cadence. An empty route can require immediate route work. These are supplied-world choices, not universal rules for every authored reality.

The trusted executor owns movement, collision, current-perception checks and cancellation through the ordinary actor action lane. Follow means keeping near a visible living actor on supported ground. It ends honestly when perception, locomotion/actions capability, target viability or route support is lost. Holding position remains ongoing work. It does not implement stealth, scent or hidden tracking.

A finite proximity choice ends once the actor actually reaches its selected distance. It requires an original stopping time and does not combine with a continuing formation or last-seen loss policy. Its distance may be positive and below the ordinary 1.5-unit separation, up to the same 12-unit upper bound; body clearance and supported navigation still govern whether it can be reached. This permits closing to an actual offered strike’s reach without performing that strike. Arrival and reaching the original time limit are distinct results. Ordinary following still holds and keeps its existing minimum. Both forms bind the selected physical life and stop if a presently perceived body has been replaced; loss of sight never discloses an unseen replacement.

A follow may also choose:

- **Relation** `behind`, `beside`, `left` or `right`: a stance judged from the direction the follower actually saw the target travel. At least 0.5 world units of observed movement gives that direction; with less evidence, or when the stance point is not walkable ground on the target's surface, the follower holds at the ordinary near distance. A held stance allows 1 world unit of drift before moving again. `beside` keeps whichever side of the target the follower starts on; `left` and `right` are the target's own sides (right-handed, Y-up world frame).
- **Loss policy** `last-seen`: on losing sight, walk to the position recorded while the target was last visible and stop there. A new sighting continues the follow only in the same encounter or with authored recognition; otherwise the follower stops at that place rather than re-identifying someone by hidden identity.
- **Stopping time** `until` a [named clock time](time.md#named-clock-times): the follow completes successfully at that instant.

Following and targeted work record where the actor itself last saw that subject. Keep at most eight such private sightings per actor, oldest forgotten first. This limit applies separately from remembered map plots. "Go to where I last saw X" walks to that record, not to X's live position.

The root `follow.ts` re-export preserves current consumers of the single rule source; it is not another writable registry. A configurable installed navigation family is the extension trigger, not an unused loader now. See [capability contracts](../../action-capabilities.md), [spatial ownership](../../spatial-world.md), and [current implementation](../../architecture.md#native-follow-activity).

## Maintained records

[Travel and map sharing](../../maintainers/spatial-world.md#sw05--ground-navigation-and-scoped-route-discovery) · [SP10](../../limits/spatial.md#sp10) · [Landscape](landscape.md) · [Travel choices](../../features/navigation/travel.md)
