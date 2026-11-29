// SPDX-License-Identifier: AGPL-3.0-only
// The preview uses the production world and export owners with a disposable database.
import { cp, mkdir, readFile, realpath } from 'node:fs/promises';
import { basename, dirname, isAbsolute, join, relative, resolve, sep } from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { z } from 'zod';
import { readAssetIndex } from '../apps/server/src/asset-configuration.js';
import { AssetRepository } from '../apps/server/src/asset-repository.js';
import { AuthorityRepository } from '../apps/server/src/authority.js';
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
import { createWorld, NPC_ID, PLAYER_ID } from '../packages/domain/src/worlds/base/world.js';
import { entityGet } from '../packages/domain/src/entity-collection.js';
import { baseFittedShieldBinding } from '../packages/domain/src/worlds/base/shield-family.js';
import { validateModuleManifest } from '../packages/domain/src/world-modules.js';
import { createDisposableDatabase } from './disposable-postgres.mjs';
import { writeRustGameServerStorage } from './rust-game-server-storage.js';
import { writeOpeningRecords } from './rust-opening-records.js';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const [output, languagePath, browserPath, combatOption, receiptPath, controlActor, ...rest] =
  process.argv.slice(2);
if (
  !output ||
  !languagePath ||
  !browserPath ||
  rest.length ||
  (combatOption !== undefined && (combatOption !== '--combat-fit-receipt' || !receiptPath))
)
  throw new Error(
    'Usage: pnpm exec tsx scripts/unreal-disposable-world.ts NEW_DIRECTORY LANGUAGE_DIRECTORY BROWSER_DIST [--combat-fit-receipt PACKAGED_RECEIPT [CONTROL_ACTOR_ID]]',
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
const fits = receipt
  ? z
      .object({
        // Art export completes before client compilation. Its pinned inputs
        // can prepare the isolated world while the matching package builds.
        art: z.object({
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
      .parse(JSON.parse(await readFile(receipt, 'utf8'))).art.combatFits
  : undefined;
const admin = process.env.OPENLEGEND_FIXTURE_ADMIN_URL;
if (!admin)
  throw new Error('Set OPENLEGEND_FIXTURE_ADMIN_URL to a disposable loopback PostgreSQL cluster.');

await mkdir(run);
const database = await createDisposableDatabase(admin);
const worldId = 'ue-preview';
const actor = fits ? (controlActor ?? PLAYER_ID) : BASE_NATIVE_PROOF.player.id;
const account = 'local-player';
const commands = createInterface({ input: process.stdin, terminal: false });
const shutdown = () => commands.close();
process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);

try {
  await initializeCollisionRuntime();
  const accounts = { creatorAccountIds: [account], playerAccountId: account };
  const artwork = fits ? await readAssetIndex() : undefined;
  const world = fits
    ? createWorld(undefined, accounts, { worldId, playerId: PLAYER_ID, residentId: NPC_ID })
    : createBaseNativeProofWorld(accounts, worldId);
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
  const opening = prepareWorldForStartup(
    {
      world,
      speed: 1,
      manuallyPaused: !fits,
      ...(artwork ? initialWorldArtwork(artwork.release) : {}),
    },
    new Map([[actor, account]]),
    [],
    false,
    [],
  );
  const setup = new PostgresDatabase(database.url);
  try {
    await writeOpeningRecords(setup, opening);
    await new AuthorityRepository(setup).provision(worldId, {
      issuer: 'https://local.openlegend.invalid',
      subject: account,
      accountId: account,
      actorId: actor,
      capabilities: ['play', 'create', 'inspect', 'manage-access', 'save'],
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
  if (artwork)
    console.log('Load the matching asset authority records and enter bind-artwork before serving.');
  console.log('Serve the release from a second terminal. Stop Rust before entering q here.');
  for await (const command of commands) {
    const name = command.trim();
    if (name === 'q') break;
    if (name === 'bind-artwork' && artwork) {
      const db = new PostgresDatabase(database.url);
      try {
        await new AssetRepository(db).bindWorld({ accountId: account }, worldId, artwork.release);
        console.log(`Bound the selected artwork to ${worldId}.`);
      } catch (error) {
        console.error(
          'Could not bind the preview artwork. Check the asset authority records and retry.',
          error,
        );
      } finally {
        await db.close();
      }
    }
  }
} finally {
  process.off('SIGINT', shutdown);
  process.off('SIGTERM', shutdown);
  commands.close();
  await database.close();
}
