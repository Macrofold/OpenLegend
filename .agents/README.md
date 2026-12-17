# Agent guidance system

[AGENTS.md](../AGENTS.md) is the entrypoint for people and agents. It routes by task intent and affected paths; matching rule/skill bodies are read on demand. No global instruction glob, network setup or proprietary agent is required.

## Layout and authority

Root instructions hold universal constraints and top-level routing. `.agents/rules/` is a repository convention, not a native Codex permission-rule format. Package `AGENTS.md` files hold local boundaries; `rules/` owns development policy; `skills/*/SKILL.md` owns reusable procedures. Topic-specific details can route through their applicable parent instead of expanding the root. Existing specifications own behavior; comments retain local reasons. References are optional research, not routing prerequisites.

Markdown links resolve from the containing document; shell commands run from the repository root unless stated otherwise. A skill read by itself still needs root and applicable path guidance.

Follow [root task authorization](../AGENTS.md#task-scope-and-authorization) for task mode and permissions. Nested guidance refines its scope; do not fork policy into editor-specific copies.

Use these canonical owners rather than restating their workflows:

- [Root](../AGENTS.md): task mode, authority, hard boundaries, completion and handoff.
- [Swarming](rules/swarming.md) covers when to delegate, [starting counts by task](rules/swarming.md#task-map), model choice and handoffs.
- [Implementation](rules/implementation.md): adaptive planning, execution and continuity for authorized product/code/tooling changes.
- [Engineering context](rules/engineering-context.md): conditional contract routes for affected behavior.
- [Performance](skills/openlegend-performance/SKILL.md): short cost/design core, then only matching technical chapters.
- [Prioritization](skills/openlegend-prioritize/SKILL.md): choosing future work by the experience it enables or protects; loaded for selection/reprioritization, not ordinary execution.
- [Rebase](skills/openlegend-rebase/SKILL.md): base selection, refresh/reconciliation, worktree/history protections and conflict stops.
- [Merge branch](skills/merge-branch/SKILL.md): explicitly requested newest-source squash integration, source provenance, conflict reporting and destination publication.
- [Review](skills/openlegend-review/SKILL.md): routine/full review behavior, fixes and finding reports.
- [Documentation](rules/documentation.md): tracker maintenance, current contracts, acceptance state and decision history.

## Compatibility

- **Codex:** Native `AGENTS.md` and `.agents/skills/`; explicitly read applicable instructions outside the startup root-to-working-directory chain. Existing sessions may need restarting after instruction changes.
- **OpenCode:** Native `AGENTS.md` and `.agents/skills/`; explicit topic links remain the fallback, not automatic imports.
- **Cursor:** Native `AGENTS.md` and `.agents/skills/`; no duplicate `.mdc` tree or always-on skill mode is needed.
- **Claude Code:** `CLAUDE.md` imports only `AGENTS.md`. The root then directs explicit reads of applicable nested instructions and canonical topic files. No duplicate `.claude/skills/` bodies are installed. The `merge-branch` slash command and the `ol-design` Claude skill entry (`.claude/skills/ol-design/SKILL.md`, which Claude Code lists and invokes as `/ol-design`) are thin adapters to their canonical skills.
- **Other agents:** Start with “Read AGENTS.md and applicable path/topic guidance before this task.” Plain Markdown is the fallback when native discovery is absent.

Loading varies by version and settings. Claude's native AGENTS fallback can be suppressed by CLAUDE files; our import deliberately retains explicit nested/topic reads. Adding `@` imports for every topic would preload them, not make them conditional. Native skill menus and successful task routing are different capabilities. [Sources](references/research.md) and [remaining validation](../docs/maintainers/agent-guidance.md) distinguish documented behavior from observed dispatch. Global/private settings and override files can change loading outside this checker's view. Reported sizes assume the canonical files; they are not an effective-policy resolver. No adapter changes tool permissions.

## Maintaining the system

Use the [guidance-maintenance skill](skills/openlegend-guidance/SKILL.md). Keep one instruction owner, narrow triggers and exact meaning. Add supporting detail behind conditional links; avoid mandatory repeated reads or a root entry for every subtopic.

After the frozen-lockfile install, `pnpm guidance:check` uses Git's inventory and the pinned YAML parser. It checks metadata, the Claude import, local inline-link targets and structural rule/skill reachability from root/scoped AGENTS. Optional guide/research links cannot rescue an orphan; an incidental link in an operational file can still satisfy the graph. Correct triggers require review, not graph inference.

Use ordinary, non-symlink guidance files and versioned link targets; newly created non-ignored files are included before staging. Local-only/ignored targets cannot satisfy the check. It also checks contributor/template/tracker links and warns about visible override or alternate CLAUDE entrypoints. Fenced examples, comments and inline code are not navigation; heading anchors, reference-style links, arbitrary Markdown and agent compliance remain outside its scope.

Size reports cover the root, longest AGENTS ancestry and total skill discovery text (names, descriptions and paths). They exclude harness overhead and loaded topic bodies, and are bytes, not tokens. Assess representative task context as well; a smaller root can still trigger excessive reading. Keep native skills directly under `.agents/skills/<name>/SKILL.md`, with shallow links to details rather than a deep skill-folder hierarchy.

Expected routing: code work uses the implementation rule, engineering map and short [root performance read requirement](../AGENTS.md#performance-guidance-before-code-work). A Jev rubric change also loads server, TypeScript, AI and verification; a PlayCanvas study camera change also loads client, TypeScript, PlayCanvas and verification, while a native camera change uses the [Unreal workflow](../docs/production-workflows/unreal/README.md), UI and verification; permission/resource transfers and persisted-model changes also load their engineering-map authorization/validation contracts; a polled client panel also loads React; a typo-only document correction loads documentation. A cross-boundary change loads the applicable union. Reading guidance for maintenance does not activate every procedure it describes.

A physical attachment or reach feature loads the spatial behavior/design checks even if implemented in domain/server files. A new repeated material process, collection query, cache or polling loop loads performance during planning, without requiring an already measured slowdown. Prose-only references still do not activate those workflows. The root routes and applicable package reminders own these required reads; [CG05](../docs/maintainers/agent-guidance.md#cg05--read-only-routing-cases) retains observed dispatch qualification.

The project `merge-branch` skill owns one reusable procedure. Its project slash entry and Developer's global skill and slash entries reference that body. The global entries need this checkout's canonical file to remain available. Other repositories use their own task guidance while executing the generic procedure. No copied workflow bodies, skill installers, permission changes or model settings are included. Review and pin vendor skills only when they add missing context. Contributors can use individual skills without installing whole collections.
