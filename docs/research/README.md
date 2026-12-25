# Research questions and synthesis

Research informs decisions; it grants no implementation or spending authority. Current contracts live in [feature](../features/README.md) and [technical](../technical/README.md) owners. Active questions use the topic entries below; settled investigations use dated topic archives.

- [World history and cultural inspiration](../../research/world_history/README.md): illustrated regional and thematic reference for a culturally mixed, grounded medieval world; historical facts and optional Open Legend ideas remain distinct.
- [Greco-Roman worlds and ancient–medieval connections](../../research/greco_roman/README.md): separate illustrated reference for c. 800 BCE–600 CE, with named local settings, everyday institutions, technologies, and dated comparisons with later worlds.
- [Music and sound sourcing](audio/README.md): original score direction, AI and library licensing, studio practice, sound production, budgets and a bounded audition plan.
- [Development-agent workflows](agent-workflows/README.md): sources, adoption rationale and unverified efficiency claims.
- [Art-creation lessons needing design](art-production/lessons-needs-design.md): concept fidelity, mesh transfer, adjustable anatomy, garment fit, complete visual review and preservation; input to existing workflows, not automatic adoption.
- [Server costs and player demand](../../research/financials/server_costs.md): subscriber/concurrency research, measured performance context and conditional compute-cost scenarios.
- [Gameplay and systems questions](gameplay-and-systems/README.md): scoped research questions retained from the former archive backlog, with current delivery owners.
- [Player appreciation of game music](player-music-appreciation/README.md): player feedback, comparative cases, source evidence and limits; no selected music direction.

- [Character bodies, clothing and animation](character-production/README.md): anatomical foundations, native ecosystems versus transfer, proposed staged validation, and the amended research brief; no source adoption or executed proof.
- [Character model selection](character-models/selection.md): proposed Cognition Lab panel, pinned research, current hosted candidates and evidence limits; no executed quality ranking.
- [Game inspiration and case studies](../../archive/02-research/game-inspiration/README.md): source dossiers and [cross-game synthesis](../../archive/02-research/game-inspiration/synthesis/README.md) at their established paths; design proposals retain their own authority.
- [Engine and runtime applications](../engine-research-guide.md): connects the [engine studies](../../research/README.md) to existing design questions, subsystem owners and evaluation work.
- [Natural resources and destruction](natural-resources-and-destruction/README.md): how other games and real woodland work handle felling, regrowth, rock, collapsing buildings and changing ground. It informs the [destructible environment](../features/destructible-environment/README.md).
- [Procedural environments](procedural-generation/README.md) explores how terrain, settlement and signs of use could shape a journey and survive later changes.
- [Existing source research](../../archive/02-research/): historical sources indexed in place, read only for a relevant question.

[Open decision owners](../maintainers/decisions/README.md) · [Verification](../verification.md) · [Benchmarks](../benchmarks/README.md)

## Archive study evidence

Use [study_archive.py](../../scripts/study_archive.py) for local retention, including handoffs between worktrees. Stop writers first. Select the complete study, including raw inputs and outputs, rejected or failed runs, reviews, manifests and cost records. Keep separately referenced evidence accessible. Use a stable private destination on an authorized machine. Keep [art payloads](../asset-workflow.md#where-files-belong) outside every checkout.

```sh
python3 scripts/study_archive.py --dry-run "$source_root" "$archive_root" study
python3 scripts/study_archive.py "$source_root" "$archive_root" study
```

The optional dry run lists selected files, their logical sizes, total bytes and possible conflicts without hashing or writing. Occupied paths may still match. Keep this listing private.

Select paths relative to the source root. Use `.` only for a dedicated study directory. For private non-art research under a checkout’s ignored `.data`, name the study paths explicitly. Choose disjoint roots and one writer per archive. New directories and files are owner-only. The helper reports incompatible permissions on reuse and leaves existing permissions unchanged. Avoid extended access grants on macOS. Links, special files, Git metadata and the reserved top-level `.study-archive` are refused.

The helper reuses matching bytes at the same path. For a new path it requests a copy-on-write clone on macOS or Linux and streams a copy if cloning is unavailable. It checks SHA-256 before publishing each new file. Different versions keep the first path intact. Find subsequent versions under `.study-archive/versions/` through the private receipt named in the command output. The receipt maps each original path to its retained path, size and digest. Rerunning unchanged inputs reuses the receipt and files.

A receipt verifies only the selected paths. Before retiring a worktree or releasing originals, compare the study plan, manifests and run records against the receipt and any separately retained evidence. Open the mapped files, including conflicting versions. If anything is missing, unreadable or uncertain, keep the source and resolve the gap. Retry against the same destination.

Never overwrite a conflict or hard-link a live file. Recipes pinning one filename use `archive_file(source, target)` and stop on conflict. Local retention does not replace worker collection, publication, backups or permission to remove originals.
