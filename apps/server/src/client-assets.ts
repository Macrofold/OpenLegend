import type { IncomingMessage, ServerResponse } from 'node:http';
import { createAssetDelivery, type AuthorizeAsset } from './asset-delivery.js';
import type { AssetResolver } from './asset-runtime.js';
import type { ViteDevServer } from 'vite';

/** The local study host serves reviewed viewers and authorized artwork. */
export interface ClientAssets {
  serve(request: IncomingMessage, response: ServerResponse, url: URL): Promise<void>;
  close(budget?: { timeoutMs: number; signal?: AbortSignal }): Promise<void>;
}
export interface ClientAssetOptions {
  authorizeAsset: AuthorizeAsset;
  assetResolver: AssetResolver;
  /** Use the host's configured finite HTTP request allowance for asset output. */
  networkCapacity?: number;
  indexPath: string;
}
export async function createClientAssets(options: ClientAssetOptions): Promise<ClientAssets> {
  const delivery = await createAssetDelivery(
    options.authorizeAsset,
    options.assetResolver,
    options.networkCapacity,
  );
  let vite: ViteDevServer;
  try {
    const { clientViteConfiguration } = await import('../../client/vite.config.js');
    const configuration = clientViteConfiguration({
      studies: true,
      indexPath: options.indexPath,
      localAssetDelivery: true,
    });
    vite = await (
      await import('vite')
    ).createServer({
      ...configuration,
      configFile: false,
      server: {
        ...configuration.server,
        middlewareMode: true,
        host: '127.0.0.1',
        hmr: false,
        ws: false,
      },
      appType: 'mpa',
    });
  } catch (error) {
    await delivery.close();
    throw error;
  }
  let closing: Promise<void> | undefined;
  return {
    close(budget) {
      closing ??= (async () => {
        const wallEnd = budget ? Date.now() + budget.timeoutMs : undefined;
        const monoEnd = budget ? performance.now() + budget.timeoutMs : undefined;
        try {
          await vite.close();
        } finally {
          await delivery.close(
            budget && wallEnd !== undefined && monoEnd !== undefined
              ? {
                  timeoutMs: Math.max(
                    1,
                    Math.floor(Math.min(wallEnd - Date.now(), monoEnd - performance.now())),
                  ),
                  signal: budget.signal,
                }
              : undefined,
          );
        }
      })();
      return closing;
    },
    async serve(request, response, url) {
      if (await delivery.serve(request, response, url)) return;
      vite.middlewares(request, response);
    },
  };
}
