# 08 · Coverage ledger and qualification

[Research index](README.md)

Completeness here means every art family has a route, not that the first town needs every asset. **First** = representative slice; **next** = needed once similarly scoped art becomes repeatable; **later/conditional** = when gameplay, authored world or proof warrants. Use the existing [art tracker](../../docs/maintainers/art-direction.md), [Unreal art guide](../../docs/production-workflows/unreal/art.md) and referenced feature owners rather than starting a second implementation backlog.

| Family | First representation / future breadth | Starts in | Typical failure to look for |
| --- | --- | --- | --- |
| Terrain and geometry | Slope, path, gulley and enterable structure; later highlands, coast, caves, cliffs, bridges and overhangs | [World](04-world-environments.md) | visual slope and collision diverge; route reads only from one angle |
| Ground/floors | Dry dirt, wet mud, gravel, stone, floor, thresholds; later paving, peat, sand, worn routes, seasonal cover | [Materials](03-materials-props-building.md) | tiling seams, fake inches, footsteps in the wrong material |
| Flora and biomes | One tree family, one understory and dry/wet transition; later species growth, crops, harvest, decay | [World](04-world-environments.md) | swaying ground contact, crunchy alpha cards, hidden route |
| Rocks and water | Two cohesive rock forms, stones and shallow ford; later rivers, cascades, lakes, coast, caves | [World](04-world-environments.md) | water depth disagrees with traversal; odd scale or foam |
| Settlement and interiors | Exterior, roof/eaves, door, step, usable bench/hearth; later farms, stone civic, workshop, docks, utilities, dungeons | [Construction](03-materials-props-building.md) | light leaks, missing reverse materials, props ungrounded |
| Building parts and authored alteration | One wall/opening/roof family and one player placement; later junctions, roof styles, damage, repairs | [Construction](03-materials-props-building.md) | grid seams, snap at slope, visually reveals private structure, placement doesn't survive reload |
| Everyday props | Some common cargo, furnishings and one tool; later workshops, books, pottery, foods, curios, signage and cargo | [Props](03-materials-props-building.md) | handles welded shut, incorrect pivot, stock-store repetition |
| Objects that change | Open/closed, full/used, equipped/dropped, clear fallbacks; later worn/damaged/repaired and layered assembly | [Props](03-materials-props-building.md) | attractive but false affordance, invalid use state or attachment |
| People and body diversity | One approved ordinary body plus recognizable face; later ages, regional populations, body variation, skin tones, scars, teeth and eyes | [People](05-characters-animation.md) | uncanny eyes, texture-only face, crowd clones, incorrect skin response |
| Wardrobe, equipment, cosmetics | Linen, wool/leather/rigid component, two layer interactions; later staged outfits, gloves, footwear, accessories, headwear, hairstyles and carried kits | [Wardrobe](05-characters-animation.md) | motion clips through plates, garment gaps after swap, jittering accessories |
| Nonhuman | One existing wildlife control; later livestock, working mounts, birds, fish, insects and rare authored creatures | [Motion](05-characters-animation.md) | rig mapped from wrong anatomy, weightless feet, unreadable silhouette |
| Performance and interactions | Reaction/head turn, gait, seated/reach, speech/lip timing and interruption; later craft, climb, assist, carry, ride and group motion | [Motion](05-characters-animation.md) | foot slide, broken contact, same gesture on everyone, delayed playback |
| Atmosphere | Day, overcast/rain and hearth dusk; later season, snow, fog, distant storms, brighter nights only by direction | [Rendering](06-rendering-effects.md) | blown exposure crossing door, rain inside, costly accumulating effects |
| Physical and magical VFX | Fire, smoke and foot splash, subtle weird cue if justified; later debris, injuries, ritual, insects, weather, impact states | [Effects](06-rendering-effects.md) | noisy, hides prompt, inaccessible flashes, cue reveals private entity |
| Audio and cinematics | Space ambience, action cue, small indoor/outdoor change; later voice/score, camera transitions, story scenes | [Effects](06-rendering-effects.md) | quiet world feels dead, spatial audio contradicts scene, cutscene taken as evidence of gameplay |
| UI, information and accessible art | Pick/interaction cue, badge, reticle, map readability and inventory visuals; later portraits, journal, building ghost, photo mode and marketing | [Gildmoss and world look](../../art-direction/decisions.md) | sign unreadable, hidden gameplay info but visible debug/UI cue, mobile or color settings lose meaning |
| Offline tools and studio collateral | Approved source package, material swatch board, modular metrics, semantic IDs; later localization, screenshots, art book and trailer | [Master plan](01-master-plan.md) | no editable source or exact version; placeholder becomes irreversible dependency |

## One-page review record per candidate

Copy only applicable fields into the existing [study record](../../docs/production-workflows/art-flows/study-record.md), not into new filler docs:

1. Player's view/use; scene/asset roles; reference ID; route and lighting; package/commit, asset revision/hash, tool model/version, hardware/profile, open and known assumptions.
2. Counterpart and allowed use, editability and replacement target, candidate runs/repair effort, actual tool costs/processing and time. Keep claimed/imputed estimates distinct.
3. Geometry (units, pivot, axes, UV, material maps and slots, bounds, LODs), variant IDs, collision/support state, interaction points, rig/contact and authored variants as applicable. Validate label source vs. actual referenced bytes.
4. Evidence: fixed matched views, moving walkthrough, clay/neutral and two lighting conditions, one action and revisit, regression on second piece/body/scene, outcome/no outcome, user selection if needed.
5. Profiles: near and far silhouette first; frame-time bands (median and high percentile/slow frames), VRAM/residency, shader/cook warnings, package size and key visible defects. Record duration/content and compare apples to apples; new thresholds need actual evidence. Classify failure visually, technically, authoritatively or procedurally. No test run or feature approved by writing the form.

### Minimum scene workload

Check first-person-like interaction distance as well as default walk; compare overcast and harsh light; walk both directions in a medium-density normal scene and review rain/fog/torch worst cases when safe. Add NPC presence, wardrobe motion and one persistent change so culling, shading and simulation-side art labels are exercised together. Run a packaged native desktop profile and a conservative profile before promotion. Confirm current packaging references exact intake, not loose editor files. A no-art smoke build cannot count as an art test. Profile short, reproducible cases on a safe host; the current [Unreal upgrade](../../docs/projects/unreal-engine-5-9-upgrade-tech-design.md) qualifies neither long safe Mac runs nor Windows equivalence.

### Three prioritization decisions after the study

- If the plain variant wins on believable play but feels bland, try changing light placement and artistic detail hierarchy before adopting another shader or asset tool.
- If the hybrid wins and is comparable in reuse, author a tiny reference family (one kit, people samples and three material charts). Promote only after a second different place works with the same rules.
- If painterly wins visually and repeatedly loses in motion/cost, keep it in paintings, story UI, dreams, maps or other controlled presentations. If it survives motion and acceptable cleanup in two families, its world use is a credible later decision, not a change already made.
