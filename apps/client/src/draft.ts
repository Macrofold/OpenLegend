import { useCallback, useSyncExternalStore, type SetStateAction } from 'react';
import type {
  GameView,
  GoalDetails,
  JournalGoal,
  PrivateJournalEntry,
} from '@open-legend/protocol';

import { workspaceStoragePrefix } from './lab-location';

type DraftStorage = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>;
type GetStorage = () => DraftStorage;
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
 * This storage namespace never grants current permission to send. */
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

export type JournalTimingDraft = { minutes?: string; repeats?: string };
export type PlanDraft = JournalTimingDraft & {
  target?: Pick<JournalGoal, 'id' | 'revision' | 'reviewAt' | 'details'> &
    Partial<Pick<JournalGoal, 'parentId'>>;
  objective?: string;
  objectiveEdited?: boolean;
  needsCurrentGoal?: boolean;
  parentId?: string | null;
  clearReview?: boolean;
  details?: Partial<Record<keyof GoalDetails, string>>;
};
export type JournalNoteDraft = JournalTimingDraft & {
  target?: Pick<PrivateJournalEntry, 'id' | 'revision' | 'remindAt' | 'encounterReminder'>;
  text?: string;
  textEdited?: boolean;
  reminder?: 'keep' | 'timed' | 'encounter';
  subjectId?: string;
  repeatEncounter?: boolean;
};

type JournalDrafts = { draft?: PlanDraft; noteDraft?: JournalNoteDraft };
const emptyJournalDrafts: JournalDrafts = {};
const journalDraftListeners = new Set<() => void>();
let journalDrafts = emptyJournalDrafts;
let journalOwner: string | null = null;
let journalRead: { scope: string; historyEpoch: GameView['historyEpoch'] } | undefined;

function notifyJournalDrafts() {
  for (const listener of journalDraftListeners) listener();
}

function subscribeJournalDrafts(listener: () => void) {
  journalDraftListeners.add(listener);
  return () => journalDraftListeners.delete(listener);
}

function writeTarget(target: { id: string; revision: number } | undefined) {
  return target && { id: target.id, revision: target.revision };
}

/** Drop read-derived values while keeping edits and their exact write target. */
function forgetJournalDraftRead(newAuthority: boolean) {
  const { draft, noteDraft } = journalDrafts;
  if (!draft && !noteDraft) return;
  journalDrafts = {
    draft: draft && {
      ...draft,
      target: writeTarget(draft.target),
      objective: draft.objectiveEdited ? draft.objective : undefined,
      // A keystroke can leave source-backed wording in a prefilled goal.
      needsCurrentGoal: !!draft.target,
      parentId: newAuthority && draft.parentId ? undefined : draft.parentId,
    },
    noteDraft: noteDraft && {
      ...noteDraft,
      target: writeTarget(noteDraft.target),
      text: noteDraft.textEdited ? noteDraft.text : undefined,
      subjectId: undefined,
    },
  };
}

/** A freshly accepted native view proves whose two in-tab Journal drafts may be shown. */
export function acceptJournalDraftAccess(view: GameView): void {
  const scope = view.access?.scope;
  if (scope && scope === journalRead?.scope && view.historyEpoch === journalRead.historyEpoch)
    return;
  const owner = scope ? composerDraftScope(view) : null;
  if (owner && owner === journalOwner) {
    forgetJournalDraftRead(
      scope !== journalRead?.scope ||
        view.historyEpoch?.split(':')[0] !== journalRead?.historyEpoch?.split(':')[0],
    );
  } else journalDrafts = emptyJournalDrafts;
  journalOwner = owner;
  journalRead = owner && scope ? { scope, historyEpoch: view.historyEpoch } : undefined;
  notifyJournalDrafts();
}

/** During stream renewal, hold only the last view's proven owner's edit out of sight. */
export function resetJournalDraftAccess(suspendFor?: string | null): void {
  if (suspendFor && suspendFor === journalOwner) forgetJournalDraftRead(true);
  else {
    journalOwner = null;
    journalDrafts = emptyJournalDrafts;
  }
  journalRead = undefined;
  notifyJournalDrafts();
}

export function useJournalDrafts(view: GameView) {
  const read =
    journalRead?.scope === view.access?.scope && journalRead?.historyEpoch === view.historyEpoch
      ? journalRead
      : undefined;
  const isCurrent = useCallback(() => read !== undefined && read === journalRead, [read]);
  const drafts = useSyncExternalStore(subscribeJournalDrafts, () =>
    isCurrent() ? journalDrafts : emptyJournalDrafts,
  );
  const refuseDraftAccess = useCallback(() => {
    if (isCurrent()) resetJournalDraftAccess();
  }, [isCurrent]);
  const withdrawDraftRead = useCallback(
    (newAuthority: boolean) => {
      if (!isCurrent()) return;
      forgetJournalDraftRead(newAuthority);
      notifyJournalDrafts();
    },
    [isCurrent],
  );
  const setField = useCallback(
    <K extends keyof JournalDrafts>(field: K, next: SetStateAction<JournalDrafts[K]>) => {
      if (!isCurrent()) return;
      const previous = journalDrafts[field];
      const value = typeof next === 'function' ? next(previous) : next;
      if (value === previous) return;
      journalDrafts = { ...journalDrafts, [field]: value };
      notifyJournalDrafts();
    },
    [isCurrent],
  );
  const setDraft = useCallback(
    (next: SetStateAction<PlanDraft | undefined>) => setField('draft', next),
    [setField],
  );
  const setNoteDraft = useCallback(
    (next: SetStateAction<JournalNoteDraft | undefined>) => setField('noteDraft', next),
    [setField],
  );
  return { ...drafts, setDraft, setNoteDraft, refuseDraftAccess, withdrawDraftRead };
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

/** Session storage keeps exact text in this tab, for this character and recipient only. */
export function readDraft(
  key: string | null,
  getStorage: GetStorage = () => window.sessionStorage,
): ComposerDraft {
  if (!key) return emptyDraft();
  try {
    const saved = getStorage().getItem(key);
    if (!saved) return emptyDraft();
    const draft: unknown = JSON.parse(saved);
    if (
      typeof draft !== 'object' ||
      draft === null ||
      !('text' in draft) ||
      typeof draft.text !== 'string' ||
      !('revision' in draft) ||
      typeof draft.revision !== 'string'
    )
      return emptyDraft();
    if ('item' in draft && draft.item !== undefined) {
      const item = draft.item;
      if (
        typeof item !== 'object' ||
        item === null ||
        !('itemId' in item) ||
        typeof item.itemId !== 'string' ||
        !('name' in item) ||
        typeof item.name !== 'string'
      )
        return emptyDraft();
      return {
        text: draft.text,
        revision: draft.revision,
        item: { itemId: item.itemId, name: item.name },
      };
    }
    return {
      text: draft.text,
      revision: draft.revision,
      ...('publicAppeal' in draft && typeof draft.publicAppeal === 'string'
        ? { publicAppeal: draft.publicAppeal }
        : {}),
    };
  } catch {
    // Privacy and quota failures must not prevent editing in memory.
    return emptyDraft();
  }
}

/** Access replacement clears every known private composer key without reading old formats. */
export function clearDraft(getStorage: GetStorage = () => window.sessionStorage): void {
  try {
    const storage = getStorage();
    for (const key of Object.keys(storage))
      if (key.startsWith(workspaceStoragePrefix + 'composer-draft:')) storage.removeItem(key);
  } catch {
    // Storage can be disabled independently of in-memory editing.
  }
}

export function saveDraft(
  key: string | null,
  draft: ComposerDraft,
  getStorage: GetStorage = () => window.sessionStorage,
): void {
  if (!key) return;
  try {
    const storage = getStorage();
    if (draft.text || draft.item) storage.setItem(key, JSON.stringify(draft));
    else storage.removeItem(key);
  } catch {
    // Storage is optional; never change a draft or its send behavior to fit it.
  }
}
