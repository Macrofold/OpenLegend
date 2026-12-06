// SPDX-License-Identifier: AGPL-3.0-only
// The preview uses the production world and export owners with a disposable database.
import { assertAssetRevisionReference, sameAssetRevision } from '@open-legend/assets';
import { cp, mkdir, readFile, realpath } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { basename, dirname, isAbsolute, join, relative, resolve, sep } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { z } from 'zod';
import { copyPreviewArtwork } from '../apps/server/src/asset-authority.js';
import { readAssetIndex } from '../apps/server/src/asset-configuration.js';
import { AssetRepository } from '../apps/server/src/asset-repository.js';
import { AuthorityRepository } from '../apps/server/src/authority.js';
import { IntegrationValues } from '../apps/server/src/integration-values.js';
import {
  initialWorldArtwork,
  prepareWorldForStartup,
} from '../apps/server/src/initial-world-preparation.js';
import { PostgresDatabase } from '../apps/server/src/postgres.js';
import {
  BASE_NATIVE_PROOF,
  createBaseNativeProofWorld,
} from '../packages/domain/src/worlds/base/native-proof.js';
import { initializeCollisionRuntime } from '../packages/spatial/src/rapier.js';
import {
  baseWorldInitialConstructionSeeds,
  NPC_ID,
  PLAYER_ID,
} from '../packages/domain/src/worlds/base/world.js';
import {
  buildBaseMainWorld,
  createBaseMainWorldCandidate,
} from '../packages/domain/src/worlds/base/main-opening.js';
import { entityGet } from '../packages/domain/src/entity-collection.js';
import { baseFittedShieldBinding } from '../packages/domain/src/worlds/base/shield-family.js';
import { validateModuleManifest } from '../packages/domain/src/world-modules.js';
import { createDisposableDatabase } from './disposable-postgres.mjs';
import { writeRustGameServerStorage } from './rust-game-server-storage.js';
import { writeOpeningRecords } from './rust-opening-records.js';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const [output, languagePath, browserPath, mode, receiptPath, controlActor, ...rest] =
  process.argv.slice(2);
const combat = mode === '--combat-fit-receipt';
const restrictedCamp = mode === '--restricted-camp';
const main = mode === '--main' || restrictedCamp || combat;
if (
  !output ||
  !languagePath ||
  !browserPath ||
  rest.length ||
  (mode !== undefined && !main) ||
  (combat ? !receiptPath : receiptPath !== undefined)
)
  throw new Error(
    'Usage: pnpm exec tsx scripts/unreal-disposable-world.ts NEW_DIRECTORY LANGUAGE_DIRECTORY BROWSER_DIST [--main | --restricted-camp | --combat-fit-receipt PACKAGED_RECEIPT [CONTROL_ACTOR_ID]]',
  );
const parent = await realpath(dirname(resolve(output)));
const run = join(parent, basename(resolve(output)));
const fromCheckout = relative(await realpath(root), run);
if (!isAbsolute(fromCheckout) && fromCheckout !== '..' && !fromCheckout.startsWith('..' + sep))
  throw new Error('Use an output directory outside the checkout.');
const language = await realpath(languagePath);
const browser = await realpath(browserPath);
const release = join(run, 'release');
const receipt = receiptPath ? await realpath(receiptPath) : undefined;
const packagedArt = receipt
  ? z
      .object({
        // Art export completes before client compilation. Its pinned inputs
        // can prepare the isolated world while the matching package builds.
        art: z.object({
          release: z.unknown(),
          combatFits: z.record(
            z.string().min(1),
            z.object({
              bodyProfile: z.string().min(1),
              sha256: z.string().regex(/^[a-f0-9]{64}$/),
              guardAttachment: z.literal(true).optional(),
            }),
          ),
        }),
      })
      .parse(JSON.parse(await readFile(receipt, 'utf8'))).art
  : undefined;
const fits = packagedArt?.combatFits;
const admin = process.env.OPENLEGEND_FIXTURE_ADMIN_URL;
if (!admin)
  throw new Error('Set OPENLEGEND_FIXTURE_ADMIN_URL to a disposable loopback PostgreSQL cluster.');
const artworkSource = main ? process.env.OPENLEGEND_FIXTURE_ARTWORK_SOURCE_URL : undefined;
if (main) {
  const source = artworkSource ? URL.parse(artworkSource) : null;
  if (
    !source ||
    !['postgres:', 'postgresql:'].includes(source.protocol) ||
    !['localhost', '127.0.0.1', '[::1]'].includes(source.hostname)
  )
    throw new Error('Set OPENLEGEND_FIXTURE_ARTWORK_SOURCE_URL to a synced local asset catalog.');
}
const artwork = main ? await readAssetIndex() : undefined;
if (packagedArt) {
  assertAssetRevisionReference(packagedArt.release);
  if (!sameAssetRevision(artwork?.release, packagedArt.release))
    throw new Error('Set OPEN_LEGEND_ASSET_INDEX to the artwork release in the package receipt.');
}

await mkdir(run);
const database = await createDisposableDatabase(admin);
const worldId = 'ue-preview';
const actor = main ? (controlActor ?? PLAYER_ID) : BASE_NATIVE_PROOF.player.id;
const account = 'local-player';
const commands = createInterface({ input: process.stdin, terminal: false });
const shutdown = () => commands.close();
process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);

try {
  await initializeCollisionRuntime();
  const accounts = { creatorAccountIds: [account], playerAccountId: account };
  const mainOpening = main
    ? buildBaseMainWorld(
        createBaseMainWorldCandidate({ worldId, ids: { player: PLAYER_ID, resident: NPC_ID } }),
        accounts,
      )
    : undefined;
  const world = mainOpening?.world ?? createBaseNativeProofWorld(accounts, worldId);
  if (fits) {
    if (!entityGet(world.entities, actor)?.actor)
      throw new Error('Choose a Main character to control in the trial.');
    world.moduleManifest.combatFits = Object.entries(fits).map(
      ([appearance, { bodyProfile, sha256, guardAttachment }]) => ({
        appearance,
        bodyProfile,
        sha256,
        assetPath: `combat-fits/${sha256}.json`,
        ...(guardAttachment ? { guard: baseFittedShieldBinding(world) } : {}),
      }),
    );
    validateModuleManifest(world.moduleManifest);
  }
  const constructionGrants = restrictedCamp ? baseWorldInitialConstructionSeeds(world) : [];
  const construction = restrictedCamp
    ? { constructionScope: 'restricted' as const }
    : (mainOpening ?? { constructionScope: 'ordinary' as const });
  const opening = prepareWorldForStartup(
    {
      world,
      speed: 1,
      manuallyPaused: !main,
      ...(artwork ? initialWorldArtwork(artwork.release) : {}),
    },
    new Map([[actor, account]]),
    constructionGrants,
    false,
    [],
  );
  const setup = new PostgresDatabase(database.url);
  try {
    await setup.transaction(async () => {
      await writeOpeningRecords(setup, opening, construction);
      if (artwork && artworkSource) {
        // Use current publication and permission records from the local mirror.
        // This fresh database owns only its own world binding and retention pins.
        const source = new PostgresDatabase(artworkSource, true);
        try {
          await copyPreviewArtwork(source, setup, artwork.release, account);
        } finally {
          await source.close();
        }
        await new AssetRepository(setup).bindWorld(
          { accountId: account },
          worldId,
          artwork.release,
        );
      }
      const authority = new AuthorityRepository(setup);
      await authority.provision(worldId, {
        issuer: 'https://local.openlegend.invalid',
        subject: account,
        accountId: account,
        actorId: actor,
        capabilities: ['play', 'create', 'inspect', 'manage-access', 'save'],
      });
      for (const grant of constructionGrants) await authority.seedConstruction(grant);
      await new IntegrationValues(setup).put(`world-timeline:${worldId}`, randomUUID());
    });
  } finally {
    await setup.close();
  }
  await writeRustGameServerStorage(
    release,
    database.url,
    artwork,
    true,
    receipt ? join(dirname(receipt), 'combat-fits') : undefined,
  );
  await cp(language, join(release, 'language'), { recursive: true });
  await cp(browser, join(release, 'browser'), { recursive: true });
  console.log(`Prepared world ${worldId} in database ${database.details.database}.`);
  console.log('Serve the release from a second terminal. Stop Rust before entering q here.');
  for await (const command of commands) {
    if (command.trim() === 'q') break;
  }
} finally {
  process.off('SIGINT', shutdown);
  process.off('SIGTERM', shutdown);
  commands.close();
  await database.close();
}
