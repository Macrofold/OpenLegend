import {
  indexedAsset,
  type AssetIndex,
  type ArtifactReference,
  type AssetRevisionReference,
} from '@open-legend/assets';
import {
  assetCacheRoot,
  readAssetConfiguration,
  readAssetIndex,
  type AssetStoragePurpose,
} from './asset-configuration.js';
import { S3AssetStorage } from './asset-storage.js';
import { AssetCache } from './asset-cache.js';
import { copyPublicAssetToCache, isPublicDeliveryReference } from './asset-public-delivery.js';

export interface OpenAssetFile {
  path: string;
  reference: ArtifactReference;
  release(): Promise<void>;
}
export interface AssetResolver {
  (repositoryPath: string, signal?: AbortSignal): Promise<OpenAssetFile>;
  reference(repositoryPath: string): ArtifactReference;
  releaseSha256: string;
  release: AssetRevisionReference;
  close(budget?: { timeoutMs: number; signal?: AbortSignal }): Promise<void>;
}
export async function createAssetResolver(
  options: {
    indexPath?: string;
    /** Already selected and validated by release preparation. */
    index?: AssetIndex;
    configPath?: string;
    cacheRoot?: string;
    purpose?: AssetStoragePurpose;
    /** Anonymous, exact public CDN/cache reads only; never use for private admission. */
    publicOnly?: boolean;
  } = {},
): Promise<AssetResolver> {
  const configuration = await readAssetConfiguration(options.configPath);
  const index = options.index ?? (await readAssetIndex(options.indexPath));
  const stores = new Map<AssetStoragePurpose, S3AssetStorage>();
  const storageFor = (reference: ArtifactReference): S3AssetStorage => {
    const purpose =
      options.purpose ??
      (reference.boundary === 'runtime'
        ? 'runtime'
        : reference.boundary === 'art-studies'
          ? 'study'
          : reference.boundary === 'art-library' || reference.boundary === 'intake'
            ? 'authoring'
            : undefined);
    if (!purpose) throw new Error('Recovery reads require an explicitly selected recovery role.');
    let storage = stores.get(purpose);
    if (!storage) {
      storage = new S3AssetStorage(configuration, purpose);
      stores.set(purpose, storage);
    }
    return storage;
  };
  const cache = new AssetCache({
    root: options.cacheRoot ?? assetCacheRoot(configuration),
    maxBytes: configuration.cache.maxBytes,
    maxEntries: configuration.cache.maxEntries,
    maxConcurrent: configuration.cache.maxConcurrent,
    transferTimeoutMs: configuration.transferTimeoutMs,
  });
  const referenceFor = (repositoryPath: string): ArtifactReference => {
    const reference = indexedAsset(index, repositoryPath);
    if (options.publicOnly && !isPublicDeliveryReference(reference))
      throw new Error('Anonymous materialization refuses private or original-library files.');
    if (reference.bytes > configuration.maxObjectBytes)
      throw new Error('Asset exceeds the configured transfer byte allowance.');
    return reference;
  };
  const open: AssetResolver = Object.assign(
    async (repositoryPath: string, signal?: AbortSignal) => {
      const reference = referenceFor(repositoryPath);
      return cache.acquire(
        reference,
        async (operation, sink) => {
          // Public bytes need no cloud credentials. Runtime/CLI callers retain
          // current permission admission before and after this exact cache read.
          if (isPublicDeliveryReference(reference))
            return copyPublicAssetToCache(
              reference,
              sink,
              operation,
              configuration.runtimeEnvironment,
            );
          await storageFor(reference).downloadInto(reference, sink, operation);
        },
        signal,
      );
    },
    {
      reference: referenceFor,
      releaseSha256: index.release.manifestSha256,
      release: index.release,
      close: async (budget?: { timeoutMs: number; signal?: AbortSignal }) => {
        try {
          await cache.close(budget);
        } finally {
          for (const storage of stores.values()) storage.close();
        }
      },
    },
  );
  return open;
}
