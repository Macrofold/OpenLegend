import type { GameView } from '@open-legend/protocol';

import { workspaceStoragePrefix } from './lab-location';
import { privateStateAccess, type PrivateStateAccess } from './private-state';

export type ComposerMode = 'speak' | 'act';
export interface ComposerItem {
  itemId: string;
  name: string;
}
export interface ComposerDraft {
  text: string;
  revision: string;
  item?: ComposerItem;
  publicAppeal?: string;
}
export const emptyDraft = (): ComposerDraft => ({ text: '', revision: '' });

/** A pause or connection renewal does not change whose private draft this is.
 * This memory namespace never grants current permission to send. */
export function composerDraftScope(view: GameView): string | null {
  const access = view.access;
  if (!access?.privateDraftScope || access.actorId !== view.player.id) return null;
  return JSON.stringify([
    access.privateDraftScope,
    view.worldId,
    access.actorId,
    view.saveTimeline ?? '',
  ]);
}

export function composerDraftKey(
  scope: string | null,
  mode: ComposerMode,
  recipientId: string | null,
  itemId: string | null = null,
): string | null {
  if (!scope) return null;
  return `${workspaceStoragePrefix}composer-draft:${JSON.stringify([scope, mode, recipientId, itemId])}`;
}

/** Same-process text belongs to this character and recipient; restart reads server state. */
export function readDraft(key: string | null, access: PrivateStateAccess): ComposerDraft {
  return key ? access.read(key, emptyDraft()) : emptyDraft();
}

/** Access replacement clears composer text without reading or writing persistent storage. */
export function clearDraft(): void {
  privateStateAccess().removeMatching((key) =>
    key.startsWith(workspaceStoragePrefix + 'composer-draft:'),
  );
}

export function saveDraft(
  key: string | null,
  draft: ComposerDraft,
  access: PrivateStateAccess,
): void {
  if (!key) return;
  if (draft.text || draft.item) access.write(key, draft);
  else access.remove(key);
}
