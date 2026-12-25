# Working with game assets

Use this guide before planning to create, import, export, capture, edit, fetch, publish, link, remove or recover asset files, catalogs, study media or their tools, even for new files or work outside the checkout. Use this guide also when inspecting assets. It covers art, models, textures, fonts, audio, video, generated scenery and study files. Incidental prose mentions do not trigger it.

Follow [shared asset authority](#shared-asset-authority) for publication and permissions. Before saving or referencing outputs, read [storage decisions](projects/game-asset-storage-feature-spec.md#2-agreed-product-decisions) and the [URL and repository contract](projects/game-asset-storage-tech-design.md#5-url-and-repository-contract). Technical changes also require the affected design sections. Use the exact selected releases, external workspaces, current permission checks and preservation gates. Preserve requested iterations with exact external references under that contract.

The [limits inventory](limits/game-asset-storage.md) owns the storage limits. The [AS tracker](maintainers/game-asset-storage.md) records migration and verification that remain unfinished; installed tooling alone does not establish that every cloud copy or viewer has been qualified.

## Where files belong

Keep all asset payloads outside every Git checkout, regardless of size. This includes standalone media and SVGs, editable Blender/source files, exported mesh or animation JSON, vector/icon bundles, captures, asset archives and study outputs. Embedded images, including base64 or percent-encoded SVG data URLs in CSS or other source files, follow the same rule. The Node asset commands, capture tool and cache check existing ancestors and symbolic-link destinations before creating output directories. Save active work in a deliberately named external directory. Publish immutable, verified copies to asset storage before recording permanent links. Temporary files and expiring download links are not durable preservation.

Preserve captures made for an art study with that study. Keep temporary gameplay diagnostics local. Never upload private playtest frames or logs as art.

For local retention of study files or exact source inputs, use the [shared archival helper](research/README.md#archive-study-evidence) in the external workspace. Keep editable outputs separate. Continue to publish and verify every required revision.

Git retains code, shaders, JSX, small semantic authored data and catalogs, licenses/attribution, prompts/recipes, exact asset descriptions and verified permanent links. Code that draws native presentation remains code; storing exported geometry or image/vector payloads in a source file does not make them code or metadata. There is no tiny-file or bootstrap-media exception; [AST01](limits/game-asset-storage.md#ast01--git-and-bootstrap-assets) owns the repository restriction. Each asset file description identifies its storage boundary, access domain, SHA-256, byte length and media type. Changing a file creates a new description and immutable asset revision. A display name or original filename does not identify its bytes.

Private library storage holds editable originals and preservation copies. Runtime storage serves the exact files selected for the game; study storage serves inspection exports, retained comparisons, captures and explicitly published source downloads. Intake holds unaccepted uploads. Recovery has separate credentials and restoration rules. Publication does not move gameplay rules, collision or character knowledge into art metadata.

Mike authorized public access to the migrated current art, sources and studies. Their original license, attribution and reference-only qualifications remain applicable. Public hosting of a reference image does not grant production rights. New collections still require their own recorded permission and intended use; do not infer public permission from this migration.

## Start and select a small scope

Run commands from the repository root. `pnpm assets help` lists the implemented options. The current curated collection is public: use explicit `--public` pulls through `assets.openlegend.ai` without AWS credentials or PostgreSQL. For private collections and operator work, `assets/config.json` selects the explicit `openlegend` AWS profile, project, Region, buckets, role permissions and local cache limits. Credentials stay in the AWS CLI/SDK session. Follow [AWS access guidance](../.agents/rules/aws.md) if that session needs authentication. Publication and current permissions live in the [shared asset authority](#shared-asset-authority); `OPEN_LEGEND_DATABASE_URL` selects this machine's own game database.

Asset pulls, inspection and installation default to `assets/locks/development.json`. Set `OPEN_LEGEND_ASSET_INDEX=/absolute/selected.index.json` for the asset CLI, web tools build and [Rust release preparation](../scripts/rust-game-server-storage.ts). An explicit CLI `--index FILE` takes precedence. The local study server defaults to `assets/locks/studies.json` and uses the selected index for both build and delivery. The running Rust server uses its release’s `assets.json`. [Unreal packaging](production-workflows/unreal/art.md#find-a-usable-source) uses the selected commit’s development index. An index grants no permission and cannot change a saved world. Inspect it before pulling.

```sh
pnpm assets inspect
pnpm assets inspect --path apps/client/src/props/art-study/source-woodland-doe/woodland-doe-quiet-motion.glb
pnpm assets pull --public --prefix apps/client/src/props/art-study/source-woodland-doe
pnpm assets verify --public --prefix apps/client/src/props/art-study/source-woodland-doe
```

`pull` prepares verified immutable cache files; `verify` also hashes the selected cached bytes. Authenticated use without `--public` checks current database permission before and after preparation. Use `--path` for one file, `--prefix` for a family or explicit `--all` when the entire selected release is intended. These commands do not synchronize the whole library or populate tracked media paths.

For an explicitly public collection, add `--public` to `pull`, `verify` or `workspace`. This mode uses the canonical public HTTP origins at `assets.openlegend.ai` and requires neither an AWS session nor the local database. It admits only exact public runtime/study references, refuses redirects and still verifies complete hashes/bytes through the same bounded cache. Private library and creator/world assets require the authenticated workflow. Public downloads can be retained locally; withdrawing a hosted file cannot retract an already downloaded copy.

The shared cache has finite bytes, entries and concurrent transfers across processes. Partial transfers reserve space, active readers pin their files, and only unused entries can be evicted. A pinned or oversized selection can exhaust capacity; reduce the requested scope or deliberately increase the configured budget after checking disk capacity. Never edit, hardlink into or manually clear a live cache. Default cache location and limits are owned by [asset configuration](../apps/server/src/asset-configuration.ts).

## Edit or generate art

Create an independent editable workspace from exact selected files:

```sh
pnpm assets workspace --public --prefix apps/client/src/props/art-study/source-woodland-doe --output /private/tmp/openlegend-art-work
```

Choose a new external output directory. Authenticated workspace creation requires current offline permission; `--public` uses the public download rules above. Both modes copy files independently from the cache and refuse overwrites. For editable library originals, supply their published source-bundle index with `--index`; the default runtime list contains the game's selected exports. Changes in this workspace are unsaved authoring work until published; they cannot modify the selected immutable release or another worktree's cache files.

For art studies and production art, the deliberately named workspace is `~/Documents/ChatGPT/OpenLegend-art/<study-id>/study/`; the [art workflow](production-workflows/art-flows/README.md#7-working-files-ids-and-records) names its stage folders. Upload every meaningful output to S3 as soon as its batch finishes and keep only the exact references locally; local files are working caches that `pnpm assets workspace` can restore. Only files very likely to be temporary stay local without upload. The `/private/tmp` paths in the generic examples on this page are illustrations for disposable checks.

For new work, save directly to a deliberately named external workspace. Keep provenance beside the output: source URL/package and license, original hashes, creator, tool/version, prompt or recipe when applicable, input revisions and known verification limits. Do not include credentials, provider job records or unrelated private files in a source bundle or public study.

Follow the [current art direction](../art-direction/decisions.md#current-direction-at-a-glance) and [art workflow](production-workflows/art-flows/README.md). Apply the [scene/tool workflow](../.agents/skills/openlegend-playcanvas/SKILL.md) for browser rendering or shared offline asset work. Storage approval does not establish visual quality, geometry correctness or runtime behavior. Retain requested iterations as exact external source/export/capture references rather than overwriting their only copies.

### Run the existing offline recipes

The `scripts/prepare-*.py`, `scripts/author-voxel-mercenary.py` and `scripts/sculpt-voxel-mercenary.py` recipes read and write a workspace with the same repository-relative asset layout. Set `OPEN_LEGEND_ASSET_WORKSPACE` explicitly; they refuse the code checkout or another Git checkout as an output destination. Fetch the required files into a new independent workspace first. For example, with the published complete study selection:

```sh
export OPEN_LEGEND_ASSET_WORKSPACE=/private/tmp/openlegend-mercenary-work
pnpm assets workspace --public --index assets/locks/studies.json --prefix apps/client/src/characters/mercenary-assets --output "$OPEN_LEGEND_ASSET_WORKSPACE"
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python scripts/prepare-mercenary-face.py
```

The model is read from that workspace and generated facial geometry is saved beside it there. Shared Blender exports likewise save GLBs, textures, editable `.blend` files and generated catalogs externally. Code and recipe hashes still refer to the checked-in scripts. Recipes that accept `--sources`, `--libraries` or `--mercenary` need the corresponding exact retained source packages in the explicitly supplied external directories. Tools with an explicit `--output`, including the generated chest and source-library exporters, validate that destination instead of choosing a repository path.

For a recipe spanning several folders, prepare a small projection of a published index containing its required files, retain that index's exact release reference, then use `workspace --all --index /absolute/selected.index.json` for that deliberately selected subset. This does not grant access beyond the published release. Keep editable inputs separate from immutable cache files. Use a fresh workspace or preserve unsaved work before rerunning a recipe that regenerates outputs inside its selected workspace.

The Blender recipes above keep generated catalogs outside Git. The survey and library scripts write to `--catalog`. [Animal](../scripts/prepare-game-animals.ts) and [prop](../scripts/prepare-game-props.ts) preparation overwrite tracked catalogs. Prop preparation also writes `selections.json`. Preserve reviewed metadata before rebuilding. Check filenames, bounds and hashes against the published files before committing catalogs, provenance and exact release selections. Preparation alone leaves the installed release unchanged.

To refresh the seven starting-world replay views, prepare an untouched, paused Main opening with seed 1086 in an owned disposable PostgreSQL database. Run the matching stand-alone Rust release on loopback with local authentication, AI provider settings absent, and `AI_BUDGET_USD=0`. Take the world ID from the reviewed opening. Leave the game idle until the capture tab signs in.

```sh
pnpm exec tsx scripts/capture-starting-art-study.ts \
  --origin http://127.0.0.1:4311 --world "$REVIEWED_WORLD_ID" \
  --output /private/tmp/starting-world-study.json
```

The command uses the running game’s normal character control, travel and permitted views. Pass `--camp-only` to capture the initial camp without walking. It refuses a different or already-started world and an existing output. It pauses the same world and releases its own control on completion. Stop the task-owned game and remove its disposable database under the [verification guidance](../.agents/rules/verification.md). Review the capture through the scene-study viewer and publish it as study data before changing the exact selected reference. Never capture a real player's world.

## Publish an exact revision

Prepare a small current-format manifest using the [shared asset types](../packages/assets/src/index.ts). It names an owner, asset, revision, files and exact dependencies, plus real rights-evidence references and relevant provenance. Each file includes SHA-256, bytes and media type. Calculate these from the actual exported file; do not copy an old digest after editing. New authoring work can be outside Git. The full tracked-repository audit command is `pnpm assets inventory --output /private/tmp/openlegend-assets.ndjson`; it does not inventory unrelated external workspaces.

Publication writes to the shared asset authority, not the game's database, so the local game can keep running and several people can publish at once. Per-file claims and revision-checked selections refuse a conflicting second publisher instead of locking everyone out. Run `pnpm assets sync` afterward to make the result visible to this machine's game.

For a fresh game database, `pnpm assets sync` can populate the catalog before [Rust storage initialization](../native/game-server/src/main.rs) (`openlegend-game-server initialize-storage RELEASE_DIRECTORY`). On an unmarked database, initialization preserves registered asset and access tables and refuses other tables in the game schemas. It creates no world. Never write the schema marker manually. A [restored catalog](#create-and-verify-recovery-checkpoints) needs independent permission reconciliation before use.

For example, given a reviewed private source manifest at `/private/tmp/doe-source.manifest.json` and its files under `/private/tmp/doe-source/`:

```sh
pnpm assets prepare --manifest /private/tmp/doe-source.manifest.json --boundary art-library --domain curated-private
pnpm assets initialize --manifest /private/tmp/doe-source.manifest.json --boundary art-library --domain curated-private
pnpm assets approve --manifest /private/tmp/doe-source.manifest.json --boundary art-library --domain curated-private --use source,private-study,offline,recovery --evidence approved-doe-source-record
pnpm assets publish --manifest /private/tmp/doe-source.manifest.json --boundary art-library --domain curated-private --operation doe-source-publication --source-root /private/tmp/doe-source
```

`prepare` computes the exact manifest reference without publishing. `initialize` establishes the explicitly selected storage domains for the authenticated operator. `approve` records permitted uses and actual evidence. `publish` verifies complete bytes, uploads immutable objects, then commits the publication. Retry an interrupted operation with the same operation ID and exact request; a new output or permission decision requires a new operation. `--expected N` supplies the current revision when changing a rights record or grant.

For public studies, select `art-studies/public`, approve `public-study` and source access as applicable, review the public projection, and pass `--public-reviewed` to publication. Runtime use has its own `private-runtime` or `public-runtime` approval. These are decisions about the intended collection, not permission to turn an arbitrary private source bundle into public game output. `grant`, `withdraw` and `authority-export` administer current access and restrictions through the same authority. Withdrawal cannot retract already downloaded files.

Installed appearance families require a published runtime release with permitted runtime descriptors, compiled JSON and their exact dependencies. Private runtime installation uses the actual admitting account's current grants and rights through the ordinary asset repository; an art-library or study release is not a runtime substitute. The installer projects only the declared participant-facing appearance fields, and private file descriptions stay outside the public browser-build manifest. Actual private byte delivery still checks the signed-in account before and after cache preparation.

`withdraw` removes the selected revision's current access, removes its recorded hosted copies where they are no longer shared by an allowed revision, and waits for the exact public cache invalidation. For a file that must be prohibited across revisions, add `--prohibit-bytes`; `--path MANIFEST_PATH` narrows that prohibition to one exact file while still withdrawing the selected revision. Supply frozen `--source-config` files when its recorded copies span trusted environments. Keep the same operation ID and exact request when resuming interrupted removal. Protected historical S3 versions remain available only through the separate recovery rules; a completed removal cannot recall copies already downloaded by someone else.

### Shared asset authority

One hosted PostgreSQL database records what has been published and who may use it for every machine and collaborator: Aurora Serverless v2 cluster `openlegend-assets` in the OpenLegend project (`us-east-2`), named in the `authority` entry of `assets/config.json`. It pauses when idle; the first command after a pause waits several seconds while it resumes. Publication, approval, grants, withdrawal, recovery, private pulls and the operator viewer connect to it directly.

Each connection signs a 15-minute IAM token from the person's own `openlegend` sign-in, as database user `openlegend_assets`; no database password is stored or shared. A sign-in lookup that has not answered after 30 seconds stops the command with a `deadline_exceeded during credentials` error; `aws sts get-caller-identity --profile openlegend --region us-east-2` checks the sign-in. The administrator password is managed and rotated by RDS in Secrets Manager and is needed only for database administration. Before first use on a machine:

1. Sign in: `aws login --profile openlegend --region us-east-2`.
2. Download Amazon's database certificate to the configured path: `mkdir -p ~/.postgresql && curl -sSf -o ~/.postgresql/rds-global-bundle.pem https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem`. Connections verify the server against it.
3. Have the project owner add the machine's public address to security group `openlegend-asset-db` (port 5432). An unlisted address times out.

The game reads releases and pins saves in its own database, so each machine keeps a copy. `pnpm assets sync` replaces this machine's copy of the shared records with the authority's current snapshot in one transaction and leaves world bindings, pins and save claims alone. Stop the local game first: sync writes the game database through its one-writer reservation. Sync refuses, changing nothing, when a local save pins a revision the authority does not record. A withdrawal reaches a machine's game at its next sync; public files never need either database.

#### Add a person or a computer

- **A person:** invite them as a team member of the OpenLegend project in [AWS Settings](https://settings.aws.com/). Their own sign-in then reaches the database; nothing is shared with them. Removing them from the project removes their access.
- **A computer or a changed home address:** the project owner adds the address (find it with `curl -s https://checkip.amazonaws.com`) and removes the old one:

  ```sh
  aws ec2 authorize-security-group-ingress --profile openlegend --region us-east-2 --group-id sg-02dcc09f297841901 --ip-permissions 'IpProtocol=tcp,FromPort=5432,ToPort=5432,IpRanges=[{CidrIp=ADDRESS/32,Description="WHO and WHICH computer"}]'
  aws ec2 revoke-security-group-ingress --profile openlegend --region us-east-2 --group-id sg-02dcc09f297841901 --protocol tcp --port 5432 --cidr OLD_ADDRESS/32
  ```

- **Secrets:** keep shared secrets in AWS Secrets Manager, readable through each person's own project sign-in; use a shared 1Password vault for secrets outside AWS. Never send them through chat, email or Git. The database administrator password is the RDS-managed secret attached to the cluster (`aws rds describe-db-clusters --profile openlegend --region us-east-2 --db-cluster-identifier openlegend-assets --query 'DBClusters[0].MasterUserSecret.SecretArn'`); RDS rotates it, so fetch it at use. Only database administration such as creating logins needs it.

#### Move a machine's existing records into the shared authority

The original publishing catalog is now in the shared authority; [AS09](maintainers/game-asset-storage.md#as09--shared-asset-authority-across-machines) records the completed migration and remaining qualification. Other machines use the setup above and `pnpm assets sync`; they do not repeat catalog recovery. If a machine needs an exact release absent from the authority, retain its local asset records and resolve that specific gap under AS09; do not reset the populated authority or run an empty-target restore over it.

Steps 1–3 below describe an initial move into a **verified empty** authority. Keep publication paused during that move, because a save pinning an omitted release would block sync. All working directories below are outside every checkout.

1. **Find the original catalog and back up with the old code.** Identify the publishing database and confirm that it contains the required exact releases; a configured game's synced copy may be incomplete. Stop its writers. Before pulling the shared-authority change, run the commands below with `OPEN_LEGEND_DATABASE_URL` naming that original database. If shared-authority code is already installed, use an isolated pre-authority checkout and confirm its CLI still reads the local database. Resolve `original_data_dir` to the original absolute operational directory, rather than the isolated checkout's default `.data`:

   ```sh
   pnpm assets recovery-create --operation shared-authority-move-YYYYMMDD --source-root "$original_data_dir" --output ~/OpenLegend-authority-move/checkpoint
   pnpm assets recovery-verify --manifest ~/OpenLegend-authority-move/checkpoint/locator.json --output ~/OpenLegend-authority-move/verified
   ```

   The order matters: after the change, `recovery-create` captures the shared authority instead. Keep `locator.json` in durable storage. Add `--source-config` as described under [recovery checkpoints](#create-and-verify-recovery-checkpoints) if its receipts name another environment.

2. **Update and set up the machine.** Bring the checkout to the code containing `pnpm assets sync`, then complete the three setup steps above (sign-in, certificate, address allowlist).

3. **Restore into the shared authority.**

   ```sh
   pnpm assets recovery-restore-catalog --source-root ~/OpenLegend-authority-move/verified
   pnpm assets recovery-reconcile --output ~/OpenLegend-authority-move/current-authority
   ```

   The first refuses if the authority already holds records, and leaves restored access quarantined; the second admits it only after checking the independent current-permission record in the recovery bucket. Neither copies or changes S3 files: the published files stay where they are.

4. **Sync and check.** With the game stopped, run `pnpm assets sync` on that machine. It must succeed: a refusal naming a missing revision means the restore was incomplete, so stop and investigate rather than retry with different data. Start the game and confirm the installed art still loads.

5. **Other machines.** On each other machine with a game database, complete setup and run `pnpm assets sync`. Afterward, publish from any set-up machine; the old local records are an ordinary synced copy.

### Common publishing problems

These were found while archiving real studies; check them before and during publication.

- **Use the shared asset authority.** Publication and permissions use `assets/config.json`'s shared authority. `OPEN_LEGEND_DATABASE_URL` names only the local game's database; synchronize it with `pnpm assets sync` after publication.
- **Check the AWS sign-in immediately before `approve` and `publish`.** The `openlegend` profile's session expires overnight and has lapsed within an hour of a successful check. Run `"$HOME/.local/bin/aws" sts get-caller-identity --profile openlegend --region us-east-2` (the [AWS rules](../.agents/rules/aws.md) explain why the explicit executable); if it fails, finish other work and ask Mike to renew the sign-in. Never request or handle his credentials. A cached identity check can still succeed while SDK or CLI credential refresh fails. For refresh errors about missing response fields, renew with `aws login` rather than changing the catalog or copying credentials.
- **Split large manifests.** A manifest of about 450 KB (roughly 2,000 files) fails with "Asset metadata exceeds the recoverable SQL record allowance"; a 141 KB manifest succeeds. Split with `splitMigrationManifest` from [the migration tools](../scripts/assets/migration.ts) (a `maxManifestBytes` of 196608 worked), publish the parts first, then a parent that pins them.
- **Freeze the folder first.** The manifest hashes files when it is built; any edit during publication leaves the working copy different from the archive. Make every edit, then build the manifest, then publish.
- **Reuse the complete existing file description for identical bytes.** In the same storage/access boundary, the admitted SHA-256, length and media type must agree. For example, `text/plain` differs from `text/plain; charset=utf-8` even when the bytes match. Use the existing descriptor in the new manifest; do not rewrite the permanent claim or change filenames to bypass it.
- **Resume, do not restart.** After a network failure or a transient "non-retryable streaming request" message, rerun the same `publish` with the same operation ID and exact request, then `verify`. Do the same after "The server is busy", seen once when two sets were published at once from one computer; let the other upload finish first.
- **Hosted study pages are frozen builds.** The hosted art and scene studies (`studyViewerBaseUrl` in `assets/delivery.json`), the navigation page and the document copies embed the studies lock they were built from, so a new studies release changes only what `pnpm assets serve` and workspace fetches use. Before saying the hosted pages changed, read the release `revisionId` in the hosted `assets/selections-*.js` chunk. To refresh them, commit the new studies lock first, because the stage records the checkout's `HEAD` as the build's base commit. Then build with `pnpm build:studies`, stage the build with `prepareCompiledStudyViewer` from [`scripts/assets/study-build.ts`](../scripts/assets/study-build.ts) (it has no CLI command), and publish it with `--sources`, `--hosting` and `--public-reviewed`. Open the new pages at their hosted address before pointing `studyViewerBaseUrl` at the new directory, so the game's link moves only to pages that load. Every font the pages' stylesheets name must be in the public studies release.
- **Shell loops in zsh:** never name a loop variable `status` (read-only) or `path` (it is `$PATH`).

### Select development or production runtime storage

Generate environment configurations from the deployed stack instead of keeping duplicate full configurations in Git:

```sh
pnpm assets environment --name development --output /private/tmp/openlegend-development-assets.json
pnpm assets environment --name production --output /private/tmp/openlegend-production-assets.json
```

Each file keeps the shared project settings and selects the verified runtime bucket, read role and public URL prefix for that environment. Development files use `https://assets.openlegend.ai/development/`; production uses `https://assets.openlegend.ai/`. Study and private-source boundaries retain their own settings. The files contain deployment addresses, not credentials, and existing files are never overwritten.

Publish the same exact reviewed runtime manifest and release to each selected environment with `publish --config /absolute/environment.json`. Use distinct operation IDs and independent `--selection` names for development and production, with `--expected N` matching each selection's current revision; a new selection starts at zero. Promotion preserves the exact asset identity and bytes, verifies the destination copy, and updates only the explicitly chosen selection. It does not install the release into a saved game.

Set `OPEN_LEGEND_ASSET_CONFIG=/private/tmp/openlegend-development-assets.json` when preparing the reviewed release, building its browser or running asset commands against development. The [Rust launcher](../README.md#run-locally) serves the exact asset index packaged in that release. Choose the production configuration and index explicitly when preparing a production release. Keep these external configurations with the operator records needed to recover publications from both environments.

Migration preparation may supply `--sources FILE` instead of a common `--source-root`. That explicit registry maps exact references to verified local files or approved historical Git blobs. It is an operator migration input, remains outside Git and grants no rights by itself. Large collections can be partitioned into bounded child manifests and an exact parent dependency set; publish the children before their parent. The [migration tools](../scripts/assets/migration.ts) prepare plans and staging without uploading or deleting originals.

Hosted viewers additionally supply `--hosting FILE`. This reviewed input binds named immutable study-page or original-path mirror destinations to the exact files admitted by that manifest. The same publisher verifies every named copy before committing, so withdrawal and recovery retain those locations along with the content-addressed objects. Partitioned viewer publication uses the hosting input filtered to each child; its parent pins their exact complete dependencies.

`publish-plan --plan FILE --sources FILE --output /external/receipts --boundary BOUNDARY --domain DOMAIN --use USES --evidence RECORD` runs a prepared partition plan in its recorded child-before-parent order through those same operations. Add `--public-reviewed` only for the reviewed public projection. Its receipts remain external and rerunning the same frozen plan resumes the same exact publication operations.

## Inspect in a browser and use files in the game

For the installed player, follow the [Unreal art workflow](production-workflows/unreal/art.md) from the selected release through the cook. The browser viewer checks source assets separately.

Open the [published art-study collection](https://assets.openlegend.ai/studies/public/viewers/navigation-81bd67a16da37540aa1b9688cc22b05b5ed495c727692cab64ab5ffd5b877d36/index.html) for the current interactive model/scene tools and preserved comparison boards. These public studies require no login. Historical boards retain their own captures, source downloads and recorded limits; the current inspection tools do not reproduce an older renderer.

```sh
pnpm assets serve --page /art-study.html --index assets/locks/studies.json
pnpm assets serve --page /scene-study.html --index /private/tmp/selected-study.index.json
```

The local viewer verifies the configured AWS identity, binds only to `127.0.0.1`, and prints a one-use login URL valid for 60 seconds. Open that URL locally. Its browser cookie and current database permission protect every selected asset and source-record download, including files described as public. Do not save or publish the login URL. The viewer permits only the selected public or curated-private collection; it is not a general browser for creator or private-world files. Stop it with Ctrl-C; it closes its own listener, renderer tooling and cache readers.

For a private character study, set `study_index` to the reviewed local index file and `catalog_path` to the catalog’s exact logical path in that index. Include every listed export’s dependencies in that same selection.

```sh
pnpm assets serve --index "$study_index" --page "/people-study.html?catalog=$catalog_path"
```

Each catalog entry gives the `definitionPath`, a review `label`, its export timestamp as ISO 8601 `createdAt`, four `presets` and its optional outfit as a `parts` array. **Body export** orders the catalog by creation time. A catalog-only link opens its newest export and pins its exact family and presets in the URL. Existing exact links open their selected export. Switching exports opens fresh appearance drafts, so save any edits you want to keep before switching.

Hosted public studies use the configured study origin under `https://assets.openlegend.ai/studies/public/`; production game files use exact public URLs under `https://assets.openlegend.ai/public/`, and development uses `https://assets.openlegend.ai/development/public/`. Select the matching environment configuration as described above. A preserved board may have a separate immutable viewer URL so its relative scripts, scene choices and source-record links continue to work. Record a permanent URL only after the exact page and its dependencies have been uploaded and verified. Private future collections use authenticated delivery, never a stored expiring signature.

Use the hosted viewer for the published study and the local study server for changes to that viewer. Use the [Unreal package procedure](../apps/unreal/README.md#build-the-first-slice) to check what the installed game actually draws.

Web tools and studies ask the shared delivery helper for a repository asset path from the selected exact list. The local delivery handler checks current database permission before and after preparation. Public runtime/study cache misses use the existing verified public HTTP download, so they need no AWS credentials; private files and original-library files retain their scoped S3 access. Keep raw S3 bucket names, credentials, arbitrary external URLs and private source catalogs out of gameplay/browser authority. Small semantic presentation metadata remains ordinary code data; exported mesh, animation, recorded scenery and vector/icon payloads are fetched as assets even when encoded as small JSON files. The client reuses the existing renderer's resources and cleanup rather than creating another loader for each scene. Runtime study catalogs include only models whose declared base, animation and depleted exports are in the installed exact release. An authoring selection whose exports are not installed keeps its existing installed depiction until publication and release selection make the replacement available; the authoring choice remains intact.

A newly initialized ordinary Main world selects the installed build's exact published runtime release in its first guarded commit. Create → Main requests the same selection from its trusted opening builder; the exact release becomes part of the reviewed initial world, and destination activation checks current asset permission and binds retention atomically. Custom openings retain their own presentation choice. Existing saved worlds are never silently rebound by a build or catalog update.

To change a saved world’s artwork for everyone, use **World operations → World artwork → Use installed game art** with save-management permission. This also works without a character. The [server](../native/game-server/src/player_http/assets/selection.rs) accepts only its installed release and saves the choice, retention pins and receipt together. After a lost reply the [browser](../apps/client/src/ui/asset-release-control.tsx) checks the receipt automatically. Use **Retry original artwork choice** only to resubmit that request. Selection leaves people, possessions and progress intact. The Rust operation does not install [character families and outfit definitions](maintainers/art/people.md#production-and-play).

With local authentication, `pnpm assets install --operation UNIQUE_ID` uses the same running server. Match `--index` or the default list to the installed release. Use a fresh ID for each distinct choice. If a reply is lost, check the saved choice before trying again. For OIDC use the signed-in browser.

Before sending, the CLI reports the operation ID, original timeline and expected selection revision. If the reply is lost, use `pnpm assets install --result --operation ID --timeline T --expected-revision N --index FILE` with those values, the same origin and the original pinned release. This only [checks the result](projects/world-recovery-tech-design.md#sl113--separate-operations-identity-from-the-catalog). A later selection may already have advanced the revision.

A clean code checkout can pull, verify and copy explicitly public files with `--public` without AWS credentials or PostgreSQL. Running a world also requires the release’s publication record and current permissions in its own PostgreSQL database. Follow [shared asset setup](#shared-asset-authority) on a new machine. With the local game stopped, run `pnpm assets sync` before creating the world or installing a new release. Sync preserves existing world selections. [Catalog restoration](#move-a-machines-existing-records-into-the-shared-authority) requires an empty authority.

### Prepare the Rust runtime asset mount

After building the Rust release, prepare its exact `assets.json` selection once in a new directory outside Git and outside the public browser build:

```sh
pnpm assets mount-runtime --server-release /external/release --output /external/runtime-assets
```

The operator command uses the existing asset identity and current catalog permissions. Use `--public` only for an entirely public runtime release. It can use the shared download cache, then copies each distinct checked file into the read-only mount. The Rust-visible files appear together after the complete selection passes. A failed preparation leaves no usable partial mount and preserves any existing destination. Prepare a different destination for another release.

Give the Rust process read access to that directory and set `OPEN_LEGEND_RUNTIME_ASSET_ROOT=/external/runtime-assets` when running `openlegend-game-server serve /external/release`. The mounted files and the installed release are inputs to the server. Current sign-in and catalog permission still govern download and selection. Preparation grants no world access and changes neither the saved artwork selection nor the publication catalog. The server needs no Node process or storage credential to serve these mounted files.

## Preserve and remove repository payloads

Before removal, inventory current tracked media, embedded payloads, generated geometry, historical changes and linked local sources. Freeze the approved history scope, preserve exact sources and provenance, publish the intended study/runtime copies, verify complete dependency closure, and qualify isolated recovery. Historical comparison pages must retain their original assets and the limits of their original verification. Missing original evidence must be identified explicitly; do not silently replace it with a different iteration.

The migration inventory and reference-rewrite tools make explicit plans first. Rewriting requires an exact original-path-to-verified-destination map; source-file links become stable source records/downloads, and dynamic galleries need a verified original-path mirror or complete equivalent mapping. Keep full inventories, staging and raw verification output outside Git. Only remove old tracked payloads after the owning [migration acceptance gates](maintainers/game-asset-storage.md) pass.

Removing tracked files makes the current checkout smaller. Old reachable Git objects remain until a separately authorized and coordinated history-reclamation operation; do not claim that checkout cleanup shrinks clones or rewrites other branches. Recovery and authority exports have separate permissions and current-restriction checks described in the [storage design](projects/game-asset-storage-tech-design.md).

## Create and verify recovery checkpoints

Use the configured recovery writer to preserve coherent publication metadata and every admitted physical asset location, including named viewer/mirror copies. `recovery-initialize --output /external/authority-work` establishes the independent current-permission marker for a new installation; normal operation reuses its configured marker and work directory. Access/rights changes must update that independent record, so an older backup cannot resurrect withdrawn content.

```sh
pnpm assets recovery-create --operation selected-asset-checkpoint \
  --output /private/tmp/asset-checkpoint \
  --server-directory /path/to/server-binary-directory \
  --server-release /path/to/exact-server-release
pnpm assets recovery-verify --manifest /private/tmp/asset-checkpoint/locator.json --output /private/tmp/asset-verified-restore
```

Stop the game server before taking a new capture. For a database with a world, `recovery-create` runs the selected Rust executable's `backup-world` command and captures the asset catalog under the same stopped-writer guard. The guard releases before uploads. The operating data directory comes from configuration or `--source-root`. Omit the Rust arguments for a catalog-only database. Use a new checkpoint identity and external work directory. Retry the same identity and directory after an interruption to reuse the verified local capture.

Keep the returned checkpoint locator in durable operator storage. `recovery-verify` uses the recovery reader, retains the checkpoint manifest and metadata locally, and streams every protected asset through a full hash check before reporting success. It does not retain those media streams in the verification directory, restore the application's database or publish recovered content.

The verified migration checkpoint has a small [checked-in exact locator](../assets/recovery/asset-migration-complete-20261017.json), so recovering its preserved collection does not depend on a temporary directory surviving. Supply that file to `recovery-verify --manifest`. It contains no credentials or saved-world data; the protected backup still requires the configured recovery permissions. Keep future checkpoint locators in durable operator storage too, rather than relying on terminal output or cache files.

When retained publication receipts name another trusted environment's buckets, supply its frozen configuration with `--source-config /external/frozen-environment.json` to `recovery-create`. Repeat the option for each required environment. The command verifies the recorded physical locations against these explicit configurations; it does not substitute the current bucket for an older receipt. Retain the configurations and locator in protected operator storage without embedding credentials.

Recovery restores into the configured asset authority. For an isolated rehearsal, pass `--config` with a copy of `assets/config.json` whose `authority` names a fresh empty database, then run `recovery-restore-catalog --source-root /private/tmp/asset-verified-restore`. The command refuses a nonempty asset catalog and keeps restored access quarantined. `recovery-reconcile --output /private/tmp/current-recovery-authority` admits access only after verifying the independently current permission record and the operator's current authority. Missing or pending permission coverage leaves the restored catalog unavailable. Restoring the wider world/database and promoting recovered private objects retain their separate owning workflows; copying an old database alone is not authorization to serve assets.

After catalog restoration and current-authority reconciliation, `recovery-restore-objects --source-root /private/tmp/asset-verified-restore --quarantine-domain recovery-isolated-check --output /private/tmp/restored-asset-locations.json` streams the exact protected object versions into private intake quarantine, checking complete destination checksums and current permission. Its receipt identifies restored locations and unavailable files. Budget for these recovery reads as well as the earlier verification reads. It does not overwrite their original buckets, expose the quarantine publicly or install the recovered assets in a game; those operations require their normal publication and installation authority.

Object restoration requires an independently current, complete authority record matching the reconciled catalog generation before and after copying. Changed, pending or missing coverage refuses completion even if private copies were already written. Keep those copies quarantined, explicitly reconcile current authority, then retry the same exact restore. A rehearsal database does not become the publication authority: promotion uses the actual owning database or an explicitly chosen fresh recovery cutover with current authority reconciled again.

Recovery rehearsal copies are untagged and remain private after verification; no automatic expiry applies to them. Record the run's successful terminal completion in UTC beside its retained proof and receipt. Each receipt's `location` records the complete destination account, Region, bucket, key and version. Wait at least seven full days after the recorded completion before an operator with existing object-tagging permission marks its exact intake key/version pairs as disposable. The original files must have verified durable preservation. Check the receipt's `reference.boundary` is `intake`, its access domain is the completed `recovery-*` run, and `location.key` starts with that run's `runs/.../restored/` prefix. Confirm no active work, unpublished output or durable consumer depends on the copy. Read its existing tags with `s3api get-object-tagging`, preserve those tags, and use `s3api put-object-tagging` with the exact `location.bucket`, `location.key` and `location.versionId` (`--version-id`) to add `asset-run-state=terminal-disposable`. The receipt's `sourceLocation` identifies the original source, not the cleanup destination. Use the configured project profile and match the recorded account and Region. Do not tag a whole prefix indiscriminately or alter protected recovery/source versions.

The operator's waiting period preserves the terminal cleanup grace. The deployed intake rule applies only to `runs/` objects with that explicit tag: current versions become eligible after seven days of object age, and noncurrent versions after seven days as noncurrent. Tagging starts no additional grace period; an older object may become eligible immediately after tagging. S3 lifecycle processing is asynchronous. Untagged work remains retained, and durable asset/recovery prefixes have no age-based expiration. The [intake retention limit](limits/game-asset-storage.md#ast06--temporary-intake-and-previews) owns this policy.

For a saved world with an asset catalog, run `recovery-verify`, keep the game stopped, and configure an empty target database and its own `OPEN_LEGEND_DATA_DIR`. Keep `openlegend-game-server` in the selected executable directory. Use the matching server release. If the saved world selected artwork, the server release must contain that exact artwork index and its files must be materialized through the normal deployment workflow.

```sh
pnpm assets recovery-restore-world \
  --source-root /private/tmp/asset-verified-restore/metadata/world \
  --server-directory /path/to/server-binary-directory \
  --server-release /path/to/exact-server-release
```

The asset operator tool verifies current authority using the configured recovery role. The stopped Rust executable installs the world, catalog and checkpoints under quarantine. The tool reads current authority again, then uses the existing catalog owner to activate the exact staged world in a short transaction. A world with no selected artwork reopens with that same choice. Its catalog and retained checkpoints remain available under their own permissions. When authority is unavailable or the selected artwork was withdrawn, the staged world and its files stay inaccessible through the server. Retry the identical backup against the unchanged target after resolving authority coverage. The asset operator tool runs separately from the game server. Launch and restart the Rust server normally afterward with Node absent.

The target starts empty, including its catalog tables. Keep the separate `recovery-restore-catalog` command for asset-only recovery. A backup without artwork authority, catalog rows or retained artwork can use the direct Rust restore command without AWS. An occupied target uses its current catalog and permissions during replacement. A readable predecessor's recovery file keeps its own asset pins. [Operational save/restore](save-and-load.md#stopped-operational-backup) · [Restore verification](verification/checkpoints-and-recovery.md#artwork-authority-during-empty-target-restore).
