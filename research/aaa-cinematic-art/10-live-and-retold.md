# 10 · Live reality and painted legend

[Research index](README.md) · [Original concept plates](02-style-study.md#two-concept-plates-and-what-they-actually-show)

**Live play:** high-fidelity cinematic 3D, with the warmer study preferred. **The legend:** an illustration about a captured or retold moment. It can emphasize, simplify or mythologize a memory without pretending to be another live view. This is an art direction; the game does not need a capture feature to use it.

## Why the middle feels different

The left and middle came from **the same image-generation call per board**, not separate Unreal builds or model quality settings. OpenAI ImageGen was asked for the same subject and framing in three treatments. Left: cool overcast, physically plausible surfaces, crisp wet ground. Middle: warmer directional light, quieter surface grain away from the subject, clearer foreground/background separation and a warm point of interest. Right: deliberate painted strokes and lost edges. The model also changed cloud, silhouette and other details, so this is a concept comparison, not a controlled A/B.

|                  | Left: photo-like realism                                                                                                       | Middle: cinematic realism                                                                                                                                  |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Light            | Cool, diffuse light across sky, gravel and fabric; many surfaces compete at similar brightness.                                | Warmer grazing light gives the shoulder, roof edge and foreground water selective highlights. Cooler hills still recede.                                   |
| Detail and depth | Gravel, oak, distant hill texture and clothing all ask for attention. It feels unusually crisp, like an image made to inspect. | Larger shadow groups and less busy distance push attention toward traveler, door and the way in. The innkeeper's face, hands and jug lead the close plate. |
| Fidelity         | Same goal of believable surface and form. A photograph-like PNG does not establish better modeling.                            | Still convincing stone, water, cloth and skin. It is more directed, not necessarily lower detail or more expensive.                                        |

Sampling the original PNGs confirmed the middle is warmer in simple red-vs-blue code values and **not brighter on average**. The ford's sampled mean red minus blue rose from +3.1 to +6.0 and the portrait's from +23.4 to +29.2 (0–255 channel scale, every fourth pixel, ignoring margins). These are image descriptions, not measured incident light or Kelvin. More selective contrast might explain the sense of presence, but it isn't a diagnosis of uncanny character anatomy. The [Monet cathedral pair](https://www.mfa.org/article/2020/rouen-cathedral-series) is a useful analogue: the same form can feel different under changing light without changing what it is made of.

### Turn the visual read into a controlled experiment

Use the [Southern resting hearth](18-first-production-rehearsal.md#1-compare-the-live-look-on-the-existing-route). Keep the same start state, assets, route, actual and displayed time, renderer, screen scale and fixed exposure. Use both Follow and Elevated so poor subject visibility isn't mistaken for an art-style problem. Check one overcast approach, the threshold and a short walk by the person; compare in motion.

1. **Neutral control** with existing materials and a gray reference.
2. **Light only:** place a warmer directional key or bounce with relatively cooler fill; change direction and warmth in separate runs if both matter. Keep exposure and grade fixed. Check what the real light does to cast shadows and material highlights.
3. **Grade only:** return to the same neutral light and try a warmer output grade. This changes the displayed image but not what the light hit. Compare whether the doorway, hand and wet stone actually improve.
4. **Detail only, if needed:** reduce far/non-focal texture or normal contrast without changing key, grade or geometry. Keep face, usable opening and material response legible. Compare selected changes together after isolation, in daylight as well as dusk.

Ask which place feels more worth approaching, whether the same doorway and person are easy to recognize, and where the moving image becomes unstable. [Light temperature](https://dev.epicgames.com/documentation/unreal-engine/light-properties-in-unreal-engine), [exposure](https://dev.epicgames.com/documentation/unreal-engine/auto-exposure-in-unreal-engine) and [filmic tone mapping](https://dev.epicgames.com/documentation/unreal-engine/color-grading-and-the-filmic-tonemapper-in-unreal-engine) are different controls. Pixel samples or fixed frames diagnose a change; they don't decide taste.

## One private legend mock

Use the already-cleared **ford concept**, or an already-approved still if available. Put one authored paintover inside a private journal-page mock. Label it clearly as a painted recollection; keep author/teller optional. Preserve the recognizable traveler, opening, direction and action. Let broad strokes, negative space, warm glow or a symbolic margin carry the emotional emphasis. A witness's impression can omit what they didn't notice; the art must never add an unseen participant, an invented outcome or a hidden place as a fact.

Show the source and illustration together. Ask: **What happened? What part reads as somebody's interpretation? Would you keep or revisit the illustration?** If it reads as straightforward footage or a mandatory reward, fix the framing/label before making anything interactive. This mock needs no Unreal work, automated capture, stored inventory item, triggers, sharing, remote reconstruction or generator. If capture is later considered, the same visibility boundary applies to capture and later viewing; raw render layers such as [CustomDepth/Stencil](https://dev.epicgames.com/documentation/unreal-engine/post-process-materials-in-unreal-engine) can expose occluded figures and must not serve as an authorized image source.

**Precedents to inspect:** [Yōtei's scenic sumi-e activity](https://www.playstation.com/en-us/games/ghost-of-yotei/characters-and-combat/) for observing a place and painting its essence; [Lost Records](https://dont-nod.com/en/games/lost-records-bloom-and-rage/) for the distinction between what a person recorded and what characters later remember; [Framestore's Tale of the Three Brothers](https://www.framestore.com/work/tale-three-brothers-harry-potter) for a clearly marked visual shift into myth. None creates an arbitrary Open Legend snapshot. See the [visual atlas](17-visual-reference-atlas.md) for the specific images and composition lessons.
