# Working with Unreal Engine 5.9

Develop the installed player on **stock 5.9.0**. The [build recipe](../../../apps/unreal/README.md#build-the-first-slice) pins the version. The [release tracker](../../maintainers/unreal-engine-5-migration.md#unreal-engine-59-upgrade) owns platform evidence and the frozen 5.8.4 comparison. The Mac Metal leak blocks release. For launches and interaction follow [background playtests](../../../.agents/rules/verification.md#background-unreal-playtests).

Start with what a player should be able to see or do. Before planning, read the applicable routes.

- [Change the client](client.md) for C++, Rust messages, controls, Slate, movement, visibility and scene lifetime.
- [Build, play or diagnose](build-and-play.md) for the smallest useful build, a reproducible session or a slow frame.
- [Use editor tools](editor.md) for unattended Python, interactive agent inspection and deciding what to automate.
- [Art and rendering](art.md) for sourcing, imports, characters, motion, landscapes, shaders, lighting and effects.

The [player contract](../../features/unreal-player/README.md) describes the intended experience. [UE01–UE08](../../maintainers/unreal-engine-5-migration.md) distinguish delivered work from open checks. Consult the [5.9 research](../../../research/unreal-engine-5-9-capabilities-and-workflows.md) for alternatives and sources when a concrete problem merits a comparison. Check actual plugin availability, support and cost on the target before depending on a capability. Keep optional trials separate from the [matched engine comparison](../../projects/unreal-engine-5-9-upgrade-tech-design.md#1-outcome-and-scope).
