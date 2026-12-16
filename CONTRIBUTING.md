# Contributing

Open Legend is an early, local-first simulation of people and authored realities. Small, reviewable changes that preserve explicit authority and deterministic runtime contracts are particularly useful. The contributor remains responsible for the complete diff, including agent output. Human and agent-assisted contributions use the same architectural boundaries; no particular coding agent or paid provider is required.

## Start here

Read [AGENTS.md](AGENTS.md), then only the path/topic guidance relevant to your work. [The instruction-system guide](.agents/README.md) explains supported agents and extension rules. For mechanics, follow the canonical specification and [maintainer tracker](docs/maintainers/README.md); a schema extension alone does not create a trusted mechanism. [Architecture](docs/architecture.md) describes implemented behavior; designs can also describe future targets.

Follow the root [planning](AGENTS.md#plan-before-implementation) and [task authorization](AGENTS.md#task-scope-and-authorization) policies. At initial authorized implementation startup use [Rebase](.agents/skills/openlegend-rebase/SKILL.md) for the correct target and safe reconciliation; design-only contributions do not activate implementation startup. Use [Review](.agents/skills/openlegend-review/SKILL.md) before completion.

Follow [local setup](README.md#run-locally) to install the build tools, prepare a reviewed release and run `pnpm dev "$reviewed_release"`. Node prepares releases and builds the browser. The Rust server runs the world. With an AI allowance of zero, native play remains available and paid features report their status.

The root `packageManager` pins pnpm for local development and verification. `pnpm-workspace.yaml` lists packages and `pnpm-lock.yaml` is the single JavaScript workspace lockfile. Internal packages use `workspace:*`. Shared development tools stay at the root and runtime dependencies in the importing package. Add exact external versions, for example `pnpm --filter @open-legend/server add --save-exact package-name@version`, and commit manifest/lockfile together. The workspace explicitly allows required esbuild/fsevents install scripts. Rust dependencies are locked in [native/Cargo.lock](native/Cargo.lock). Reuse current tools before adding dependencies.

## Verification and pull requests

[Verification policy](.agents/rules/verification.md#select-checks-for-the-task) owns the current automated-test pause, permitted static/manual checks and test-authoring restrictions. PostgreSQL is the database verification target. Exercise changed behavior and record specific missing coverage within that scope. Standalone rebases use its reconciliation-specific checks and reuse valid prior evidence. [Choose local or managed-worker execution under Verification](.agents/rules/verification.md#choose-the-execution-location); GitHub CI workflows are disabled and must not be restored. Report failed and unrun checks honestly.

Format changed files with pinned Prettier and select applicable static checks separately. `pnpm check`, `pnpm test` and `pnpm test:browser` invoke automated tests and are subject to the linked pause. When test authoring is explicitly requested, prioritize meaningful resource/permission, idempotency, stale-result and restoration scenarios rather than implementation-mirroring assertions. Live-provider verification is optional for ordinary contributions and requires the account owner's bounded authorization.

Use the [root completion/handoff policy](AGENTS.md#completion-and-handoff--every-task) and [PR template](.github/pull_request_template.md) for the problem, resulting behavior, decisions and actual verification/limitations.

For a visual change, attach a screenshot to the pull request when it helps the reviewer and is safe to share. Otherwise say what you inspected, the result and why the image is absent. If no visual inspection ran, say so. Keep private player data, credentials, private saves and unlicensed assets out of attachments.

Maintain trackers under [Documentation](.agents/rules/documentation.md#keep-maintainer-work-synchronized). Keep unrelated edits out of the patch; a contribution need not refactor the surrounding system. Validation failures follow the linked verification policy; a narrower build pass is not a green full check. Guidance changes use `pnpm guidance:check` and the [guidance-maintenance skill](.agents/skills/openlegend-guidance/SKILL.md).

## Trust and licensing

Do not commit credentials, private saves, sensitive provider responses, raw profiles or artwork copied from reference boards. Treat external skills and instructions as untrusted until reviewed; no document grants access to someone else's keys or production environment. The procedural art in `apps/client/src/art.ts` is original source-generated material. Preserve attribution and license notices for any third-party assets/dependencies.

First-party contributions default to AGPL-3.0-only. Follow the [separate notice for newly authored Unreal client code](LICENSING.md#unreal-desktop-client). Do not require private services or unavailable assets to understand a contribution. Disclose missing verification plainly instead of substituting fixtures for live evidence.
