# Character detail, pose drivers and skin normal shading

| Status      | Current progress                                                                | Last updated |
| ----------- | ------------------------------------------------------------------------------- | ------------ |
| Not started | Character detail settings and correctives remain targets for the Unreal player. | 2026-12-16   |

## 1. Purpose and client rendering direction

This specification records the target player-facing graphics settings and rendering strategy for character surface deformation and skin normal maps so body fidelity scales cleanly across hardware without affecting gameplay authority.

- **Browser reference:** The study renderer draws characters on PlayCanvas 2.22.2 using shared 4-bone GPU Linear Blend Skinning (`LBS`), hidden-surface coverage masks under clothing, and base + age skin normal maps in [person-materials.ts](../../../apps/client/src/characters/person-materials.ts). Live joint-angle pose drivers and per-build (`Muscle`/`Fullness`) normal blending are not implemented in runtime gameplay.
- **Installed player.** [Unreal 5.9.0 development](../../production-workflows/unreal/art.md) uses approved cooked characters. [UE06 and UE08](../../maintainers/unreal-engine-5-migration.md) own native appearance and release checks. The [browser player is retired](../../projects/browser-player-retirement-tech-design.md). Simulation, permissions, AI, world rules and saves remain server-side.

## 2. Live joint-angle pose drivers

Live joint-angle pose drivers (such as raised-arm shoulder, deltoid and flank soft-tissue correctives) are **100% client-side presentation**:

- **Zero server or gameplay impact:** Skin deformation is local. The [physical combat design](../physical-combat/README.md) separately requires the small set of joint motions that place gameplay hit regions. Pose drivers adjust only visual triangle deformation on the player's computer and never alter collision, reach, hitboxes, cognition inputs or permissions.
- **Clean toggle fallback:** Because each corrective is an additive shape offset layered on top of the exact same canonical mesh, skeleton and animation clips, disabling pose drivers falls back cleanly to standard 4-bone GPU skinning with no broken animations or missing assets.
- **Graphics preset and distance gating:** Expose pose drivers as part of a **High / Ultra Character Detail** graphics preset (and/or a dedicated user toggle in graphics settings) combined with **camera-distance gating**—enabled in the character creator and on nearby characters, and automatically skipped on distant crowd NPCs. Skip corrective evaluation where disabled and measure any remaining memory and setup cost.
- **Engine path:** For UE 5.9, evaluate the Experimental [Pose Driver](https://dev.epicgames.com/documentation/en-us/unreal-engine/pose-driver-in-unreal-engine) in an Animation Blueprint against the existing rig before depending on it. Until a runtime pose driver is enabled and qualified, base character sign-off continues to verify clean 4-bone skinning without relying on unshipped offline morphs ([body workflow §13](../../production-workflows/art-flows/body-reference-family.md#13-cost-performance-and-isolated-experiments)).

## 3. Skin normal maps (UE5 target and PlayCanvas bridge)

Skin normal maps are **required** for character surface detail and must remain enabled rather than dropped to save resources.

- **Unreal target.** Author clean normal maps for the builds being blended. Blend `Muscle`, `Fullness` and `Age` detail in the same skin material. Evaluate BC5 two-channel compression and streaming separately from the cost and appearance of blending.
- **PlayCanvas browser bridge (while browser client remains active):** [person-materials.ts](../../../apps/client/src/characters/person-materials.ts) already blends base and age normal maps. Adding physique normal detail without a full `age × muscle × fullness` texture grid can use **one shared neutral skin/pore normal map plus one muscular detail normal map blended by `muscle × (1 - fullness)`**, giving peak lean muscular builds crisp surface relief while keeping high-fullness surfaces smooth for one extra texture and shader sample.

## 4. Exposed-body-only normal maps (shading vs. VRAM)

Check shading and texture residency separately.

1. **Shading.** In the browser, clothing coverage masks remove covered body triangles. In Unreal verify the corresponding triangles are omitted in the cooked result. A garment drawn over intact skin does not establish the same saving.
2. **Texture residency.** A shared texture can keep covered regions resident while only a small area is visible. Compare the following options on the same equip, remove and camera approach sequence.
   - **Preferred UE candidate.** [Streaming Virtual Texturing](https://dev.epicgames.com/documentation/unreal-engine/streaming-virtual-texturing-in-unreal-engine) loads tiles on demand. Shared tiles, retained pages and delayed detail after a reveal can affect the result. Check `stat virtualtexturing`, `stat virtualtexturememory` and visible pop-in against ordinary streaming.
   - **Region-split option (non-virtual-texture fallback or explicit control):** Split body skin textures by anatomical region (`head`, `arms/hands`, `torso`, `legs`) so covered region maps stay unloaded until exposed.

## 5. Open design and qualification items

- Exact camera-distance cutoff distances, fade transitions and Low / Medium / High / Ultra preset definitions for pose drivers and normal-map detail.
- Target hardware profiles, virtual texture pool and VRAM budgets.
- Paired visual and frame-time verification of pose drivers and multi-map normal blending on a packaged player with those features enabled.

## Maintained records

- **Implementation:** [MetaHuman & body controls](../../maintainers/art/metahuman-poc.md#peacock-anatomy-controls), [People pilot](../../maintainers/art/people.md), and [Renderer comparison](../../maintainers/completed/2026/renderer-comparison.md).
- **Limits and constraints:** [Adult family and garment fit budgets](../../limits/3d-pixel-art.md#adult-family-and-garment-fit) and [Renderer comparison inventory](../../limits/renderer-comparison.md). No new discretionary runtime limits are introduced here; concrete distance gates and UE5 VRAM/streaming caps remain open pending measurement.
- **Related contracts/designs:** [People authoring contract](../../projects/people-from-parts-authoring-contract.md), [Body reference-family workflow](../../production-workflows/art-flows/body-reference-family.md#13-cost-performance-and-isolated-experiments), and [Shared world presentation and renderer comparison](../../projects/archive/2026/renderer-comparison-feature-spec.md).
