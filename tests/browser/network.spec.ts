import { expect, test } from '@playwright/test';
import { createHash, randomUUID } from 'node:crypto';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';
import { clientViteConfiguration } from '../../apps/client/vite.config.js';
import { blockExternalBrowserRequests } from '../fixtures/browser.js';
import { rustBrowserGame } from '../fixtures/rust-browser.js';
import type { GameView, InviteView, OperationsView } from '@open-legend/protocol';

declare global {
  interface Window {
    __operationsProbe: {
      holdReads: boolean;
      reads: number;
      creates: number;
      original?: { id: string; label: string };
    };
  }
}

test('the actual browser helper consumes a large complete game projection and releases its request slot', async ({
  page,
}, info) => {
  const game = await rustBrowserGame();
  const { base } = game;
  try {
    await blockExternalBrowserRequests(page);
    await page.goto(base + '/auth/login');
    const client = randomUUID();
    const native = await page.request.get(base + '/api/state', {
      headers: { 'X-OL-Client': client! },
    });
    expect(native.ok()).toBe(true);
    const projection = (await native.json()) as GameView;
    const source = projection.entities[0]!;
    const description = 'A'.repeat(65_536);
    const marker = 'end-of-complete-projection';
    projection.entities.push(
      ...Array.from({ length: 128 }, (_, index) => ({
        ...source,
        id: `${source.id}:network-qualification:${index}`,
        description: index === 127 ? description + marker : description,
      })),
    );
    const serialized = JSON.stringify(projection);
    const bytes = Buffer.byteLength(serialized);
    expect(bytes).toBeGreaterThan(8 * 1024 * 1024);
    await page.route('**/api/state?network-qualification=large', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        headers: { 'Content-Length': String(bytes) },
        body: serialized,
      }),
    );
    const evidence = await page.evaluate(async () => {
      const modulePath = '/assets/network-tools.js';
      const tools = (await import(
        modulePath
      )) as typeof import('../../apps/client/src/network-tools.js');
      const heap = () =>
        (performance as Performance & { memory?: { usedJSHeapSize: number } }).memory
          ?.usedJSHeapSize;
      const before = heap();
      const result = await tools.browserRequest('/api/state?network-qualification=large', {
        credentials: 'same-origin',
        cache: 'no-store',
      });
      const view = result.body as GameView;
      const after = heap();
      return {
        status: result.status,
        bytes: new TextEncoder().encode(JSON.stringify(view)).byteLength,
        entityCount: view.entities.length,
        lastId: view.entities.at(-1)!.id,
        lastDescription: view.entities.at(-1)!.description!.slice(-26),
        owner: tools.browserNetworkSnapshot().find((owner) => owner.role === 'browser-api-reads'),
        heapBeforeBytes: before,
        heapAfterBytes: after,
        heapDeltaBytes: before === undefined || after === undefined ? undefined : after - before,
      };
    });
    expect(evidence).toMatchObject({
      status: 200,
      bytes,
      entityCount: projection.entities.length,
      lastId: projection.entities.at(-1)!.id,
      lastDescription: marker,
      owner: { occupied: 0, active: 0, unsettled: 0, quarantined: 0 },
    });
    await info.attach('large-complete-projection.json', {
      body: JSON.stringify(evidence, null, 2),
      contentType: 'application/json',
    });
    console.log('Large complete browser projection:', JSON.stringify(evidence));
  } finally {
    await page.close();
    await game.close();
  }
});

test('operations retains the original uncertain invitation and recovers a failed refresh without resending it', async ({
  page,
}, info) => {
  const game = await rustBrowserGame({ godMode: true });
  const { base } = game;
  try {
    await blockExternalBrowserRequests(page);
    await page.clock.install();
    await page.addInitScript(() => {
      const original = window.fetch.bind(window);
      const probe: Window['__operationsProbe'] = (window.__operationsProbe = {
        holdReads: false,
        reads: 0,
        creates: 0,
      });
      window.fetch = async (input, init) => {
        const path = new URL(String(input), location.href).pathname;
        if (path === '/api/operations') {
          probe.reads++;
          if (probe.holdReads) return new Promise<Response>(() => {});
        }
        if (path === '/api/invites/create') {
          probe.creates++;
          probe.original = JSON.parse(String(init?.body)) as { id: string; label: string };
          // Synthetic acceptance with a lost reply. The fixture's list below
          // supplies the saved original ID; no invitation is created externally.
          return new Promise<Response>(() => {});
        }
        return original(input, init);
      };
    });
    const invites: InviteView[] = [];
    let audience: 'original' | 'renewed' | 'replacement' = 'original';
    await page.route('**/api/operations', async (route) => {
      const native = await route.fetch();
      const view = (await native.json()) as OperationsView;
      expect(view.ok).toBe(true);
      expect(view.capabilities).toContain('manage-access');
      await route.fulfill({
        response: native,
        json: {
          ...view,
          mode: 'oidc',
          ...(audience === 'original'
            ? {}
            : {
                scope: `${view.scope}:${audience}`,
                clock: {
                  ...view.clock,
                  day: audience === 'renewed' ? 77 : 78,
                  seconds: view.clock.seconds + (audience === 'renewed' ? 76 : 77) * 86_400,
                },
              }),
          ...(audience === 'replacement'
            ? { worldId: 'replacement-world', accountId: 'replacement-account' }
            : {}),
          access: { ...view.access, invites: audience === 'replacement' ? [] : invites },
        },
      });
    });
    await page.goto(base + '/auth/login?returnTo=%2F%3Fview%3Doperations');
    await page.getByRole('tab', { name: 'People and invitations', exact: true }).click();
    await page.getByLabel('Who is this for?', { exact: true }).fill('Network qualification');
    await page.getByRole('combobox', { name: 'Role', exact: true }).selectOption('spectator');
    const create = page.getByRole('button', { name: 'Create invite link', exact: true });
    await create.click();
    await expect.poll(() => page.evaluate(() => window.__operationsProbe.creates)).toBe(1);
    const original = (await page.evaluate(() => window.__operationsProbe.original))!;
    invites.push({
      ...original,
      role: 'spectator',
      capabilities: ['spectate'],
      status: 'pending',
      createdAt: Date.now(),
      expiresAt: Date.now() + 86_400_000,
    });
    // A matching label is not identity. Only the exact original saved ID may
    // receive the recovery marker, even beside another invitation to that name.
    invites.push({ ...invites[0]!, id: randomUUID() });
    await page.clock.fastForward(30_001);
    await expect(create).toBeEnabled();
    await expect(page.getByText('Original unconfirmed invitation', { exact: true })).toBeVisible();
    await expect(page.getByRole('status').filter({ hasText: original.label })).toContainText(
      'Check the entry marked “Original unconfirmed invitation”',
    );
    await expect(page.getByLabel('Invite link', { exact: true })).toHaveCount(0);
    await page.evaluate(() => {
      window.__operationsProbe.holdReads = true;
    });
    const refresh = page.getByRole('button', { name: 'Refresh world status', exact: true });
    await refresh.click();
    await page.clock.fastForward(15_001);
    await expect(page.getByRole('alert')).toContainText('The previous view remains visible.');
    await expect(page.getByText('Original unconfirmed invitation', { exact: true })).toBeVisible();
    await expect(refresh).toBeEnabled();
    await page.screenshot({ path: info.outputPath('bounded-operations-recovery.png') });
    await page.evaluate(() => {
      window.__operationsProbe.holdReads = false;
    });
    await refresh.click();
    await expect(page.getByRole('alert')).toHaveCount(0);
    expect(await page.evaluate(() => window.__operationsProbe.creates)).toBe(1);
    await expect(page.getByText('Original unconfirmed invitation', { exact: true })).toBeVisible();
    // A refreshed control/permission scope is still this account's unresolved
    // request. Its exact correlation and the unsent form remain available.
    audience = 'renewed';
    await refresh.click();
    await expect(page.locator('.ol-operations-clock')).toContainText('Day 77');
    await expect(page.getByText('Original unconfirmed invitation', { exact: true })).toBeVisible();
    await expect(page.getByRole('status').filter({ hasText: original.label })).toContainText(
      'is unconfirmed',
    );
    await expect(page.getByLabel('Who is this for?', { exact: true })).toHaveValue(original.label);
    await page.screenshot({ path: info.outputPath('bounded-operations-renewed-scope.png') });
    // The existing account/world owner resets every protected operations panel.
    // It must not be replaced with a key that resets drafts on every refresh.
    audience = 'replacement';
    await refresh.click();
    await expect(page.locator('.ol-operations-clock')).toContainText('Day 78');
    await expect(page.getByText('Original unconfirmed invitation', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('status').filter({ hasText: original.label })).toHaveCount(0);
    await expect(page.getByLabel('Who is this for?', { exact: true })).toHaveValue('');
    expect(await page.evaluate(() => window.__operationsProbe.creates)).toBe(1);
  } finally {
    await page.close();
    await game.close();
  }
});

function triangleGlb(): Buffer {
  const binary = Buffer.alloc(44);
  [-0.5, -0.5, 0, 0.5, -0.5, 0, 0, 0.5, 0].forEach((value, index) =>
    binary.writeFloatLE(value, index * 4),
  );
  [0, 1, 2].forEach((value, index) => binary.writeUInt16LE(value, 36 + index * 2));
  const json = Buffer.from(
    JSON.stringify({
      asset: { version: '2.0' },
      buffers: [{ byteLength: binary.length }],
      bufferViews: [
        { buffer: 0, byteOffset: 0, byteLength: 36, target: 34962 },
        { buffer: 0, byteOffset: 36, byteLength: 6, target: 34963 },
      ],
      accessors: [
        {
          bufferView: 0,
          componentType: 5126,
          count: 3,
          type: 'VEC3',
          min: [-0.5, -0.5, 0],
          max: [0.5, 0.5, 0],
        },
        { bufferView: 1, componentType: 5123, count: 3, type: 'SCALAR' },
      ],
      meshes: [{ primitives: [{ attributes: { POSITION: 0 }, indices: 1 }] }],
      nodes: [{ mesh: 0 }],
      scenes: [{ nodes: [0] }],
      scene: 0,
    }),
  );
  const padded = Buffer.alloc(Math.ceil(json.length / 4) * 4, 0x20);
  json.copy(padded);
  const output = Buffer.alloc(12 + 8 + padded.length + 8 + binary.length);
  output.writeUInt32LE(0x46546c67, 0);
  output.writeUInt32LE(2, 4);
  output.writeUInt32LE(output.length, 8);
  output.writeUInt32LE(padded.length, 12);
  output.writeUInt32LE(0x4e4f534a, 16);
  padded.copy(output, 20);
  output.writeUInt32LE(binary.length, 20 + padded.length);
  output.writeUInt32LE(0x004e4942, 24 + padded.length);
  binary.copy(output, 28 + padded.length);
  return output;
}

test('optional icon failure leaves Operations usable and renderer resources survive late-owner replacement', async ({
  page,
}, info) => {
  const game = await rustBrowserGame({ godMode: true });
  const { base } = game;
  const directory = await mkdtemp(join(tmpdir(), 'openlegend-renderer-network-'));
  try {
    const bytes = triangleGlb();
    const sha256 = createHash('sha256').update(bytes).digest('hex');
    const indexPath = join(directory, 'index.json');
    await writeFile(
      indexPath,
      JSON.stringify({
        release: {
          owner: { kind: 'collection', id: 'network-qualification' },
          assetId: 'renderer-fixture',
          revisionId: 'triangle',
          manifestSha256: 'f'.repeat(64),
        },
        files: {
          'apps/client/src/props/network-qualification.glb': {
            sha256,
            bytes: bytes.length,
            mediaType: 'model/gltf-binary',
            boundary: 'runtime',
            accessDomain: 'public',
          },
        },
      }),
    );
    const configuration = clientViteConfiguration({ indexPath, localAssetDelivery: true });
    const result = await build({
      ...configuration,
      configFile: false,
      logLevel: 'error',
      build: {
        ...configuration.build,
        write: false,
        emptyOutDir: false,
        rolldownOptions: {
          ...configuration.build?.rolldownOptions,
          input: fileURLToPath(
            new URL('../../apps/client/test-fixtures/renderer-network.ts', import.meta.url),
          ),
          output: {
            format: 'es',
            entryFileNames: 'renderer-qualification.js',
            chunkFileNames: '[name]-[hash].js',
          },
        },
      },
    });
    const outputs = (Array.isArray(result) ? result : [result]).flatMap((output) =>
      'output' in output ? output.output : [],
    );
    await blockExternalBrowserRequests(page);
    const installed = JSON.parse(
      await readFile(new URL('../../assets/locks/development.json', import.meta.url), 'utf8'),
    ) as { files: Record<string, { sha256: string }> };
    const iconPath = 'apps/client/src/design-system/gildmoss/icons/runtime-catalog.json';
    const iconsSha256 = installed.files[iconPath]!.sha256;
    let iconFailures = 0;
    await page.route('**/*', async (route) => {
      const url = decodeURIComponent(route.request().url());
      if (url.includes(iconsSha256) || url.includes(iconPath)) {
        iconFailures++;
        return route.abort('failed');
      }
      return route.fallback();
    });
    await page.route('**/__renderer-qualification/*', async (route) => {
      const name = new URL(route.request().url()).pathname.split('/').at(-1);
      const output = outputs.find((candidate) => candidate.fileName === name);
      if (!output || output.type !== 'chunk') return route.abort('failed');
      return route.fulfill({ status: 200, contentType: 'text/javascript', body: output.code });
    });
    // Establish the real local session without first booting an anonymous
    // document, so one app entry means one catalog request.
    const login = await page.request.get(base + '/auth/login');
    expect(login.ok()).toBe(true);
    await login.dispose();
    await page.goto(base + '/?view=operations');
    const refresh = page.getByRole('button', { name: 'Refresh world status', exact: true });
    await expect(refresh).toBeEnabled();
    expect(iconFailures).toBe(1);
    const evidence = await page.evaluate(
      async (contents) => {
        const path = '/__renderer-qualification/renderer-qualification.js';
        const tools = (await import(
          path
        )) as typeof import('../../apps/client/test-fixtures/renderer-network.js');
        const canvas = document.createElement('canvas');
        canvas.id = 'network-replacement-qualification';
        canvas.width = canvas.height = 128;
        document.body.appendChild(canvas);
        try {
          return await tools.qualifyRendererNetwork(canvas, contents);
        } finally {
          canvas.remove();
        }
      },
      [...bytes],
    );
    expect(evidence.download).toMatchObject({
      accepted: false,
      oldAssets: 0,
      successorCurrent: true,
      successorVertices: 3,
      owner: { occupied: 0, active: 0, unsettled: 0, quarantined: 0 },
    });
    expect(evidence.parser).toMatchObject({
      accepted: false,
      cleanupWasAwaited: true,
      oldAssets: 0,
      successorCurrent: true,
      successorVertices: 3,
      successorIndices: 3,
      owner: { occupied: 0, active: 0, unsettled: 0, quarantined: 0 },
    });
    expect(evidence.parser.successorAssets).toBeGreaterThan(0);
    expect(evidence.retired).toEqual({
      vertexBufferReleased: true,
      indicesReleased: true,
      registryReleased: true,
    });
    await expect(refresh).toBeEnabled();
    await info.attach('renderer-network-retirement.json', {
      body: JSON.stringify(evidence, null, 2),
      contentType: 'application/json',
    });
    console.log('Actual renderer retirement:', JSON.stringify(evidence));
    await page.screenshot({ path: info.outputPath('optional-icon-and-renderer-retirement.png') });
  } finally {
    await page.close();
    await game.close();
    await rm(directory, { recursive: true, force: true });
  }
});
