import { useSyncExternalStore, type SetStateAction } from 'react';
import { readInventoryCommand, type PendingCommand } from './inventory-command-record';
import type { ApiResult, CommandInput, ItemTradeView, TradeLotView } from '@open-legend/protocol';

export interface TradeDraftLot {
  lot: TradeLotView;
  quantity: string;
  /** Personal history cut that authorized the display of a requested item. */
  disclosureEpoch?: string;
  /** A different compact offer can remain visible after a deliberate choice from remembered items. */
  comparedOffer?: string;
  /** Once the exact terms disappear, only removing this row releases its submission block. */
  needsReview?: true;
}

/** Preserve the private edit and exact identity without retaining withdrawn display facts. */
export function hideRequestedLot(row: TradeDraftLot, needsReview = row.needsReview): TradeDraftLot {
  const { disclosureEpoch, lot, quantity } = row;
  if (disclosureEpoch === undefined && lot.quantity === 0 && row.needsReview === needsReview)
    return row;
  return {
    quantity,
    needsReview,
    lot: {
      id: lot.id,
      revision: lot.revision,
      placementRevision: lot.placementRevision,
      contentsRevision: lot.contentsRevision,
      name: '',
      label: '',
      description: '',
      quantity: 0,
      whole: false,
    },
  };
}
export interface TradeDraft {
  give: TradeDraftLot[];
  receive: TradeDraftLot[];
  prior?: { id: string; revision: number };
  constructionUse?: NonNullable<ItemTradeView['offers'][number]['constructionUse']>;
}
interface SavedTradeDraft {
  draft?: TradeDraft;
  reviewed: Record<string, number>;
}

type TradeState = SavedTradeDraft & {
  uncertain: boolean;
  inventoryReceipt?: string;
  pending: boolean;
  inventoryReadBlocked: boolean;
};
type InventoryRecovery = { keys: string[]; scope: string };
interface TradeDraftStore {
  recovery?: InventoryRecovery;
  configureRecovery(recovery?: InventoryRecovery): void;
  refreshRecovery(): TradeState;
  getSnapshot(): TradeState;
  subscribe(listener: () => void): () => void;
  update(change: (previous: TradeState) => TradeState): void;
  start(): symbol | undefined;
  isCurrent(attempt: symbol): boolean;
  finish(attempt?: symbol): void;
  active: boolean;
}
const stores = new Map<string, TradeDraftStore>();
type OfferRevisions = ReadonlyArray<Pick<ItemTradeView['offers'][number], 'id' | 'revision'>>;

/** Forget private in-memory copies with the same access/timeline cleanup as other private drafts. */
export function clearTradeDrafts(): void {
  for (const store of stores.values()) store.active = false;
  stores.clear();
}
function tradeDraftStore(key: string, offers: OfferRevisions): TradeDraftStore {
  const existing = stores.get(key);
  if (existing) return existing;
  let value: TradeState = {
    reviewed: Object.fromEntries(offers.map((offer) => [offer.id, offer.revision])),
    uncertain: false,
    inventoryReceipt: undefined,
    pending: false,
    inventoryReadBlocked: false,
  };
  const listeners = new Set<() => void>();
  let submission: symbol | undefined;
  const store: TradeDraftStore = {
    active: true,
    configureRecovery(recovery) {
      if (
        store.recovery?.scope === recovery?.scope &&
        JSON.stringify(store.recovery?.keys) === JSON.stringify(recovery?.keys)
      )
        return;
      store.recovery = recovery;
      // First use and changed request ownership must guard the first render.
      // Ordinary snapshot reads reuse this result without repeating recovery lookups.
      if (readRecovery() && listeners.size)
        queueMicrotask(() => {
          // A caller configures its key while rendering; notify existing readers
          // after that render instead of updating another component inside it.
          if (store.active) for (const listener of listeners) listener();
        });
    },
    refreshRecovery() {
      if (readRecovery()) for (const listener of listeners) listener();
      return value;
    },
    getSnapshot: () => value,
    subscribe(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    update(change) {
      // An acknowledgment from an old account/timeline must not repopulate private work.
      if (!store.active) return;
      const next = change(value);
      if (next === value) return;
      value = next;
      for (const listener of listeners) listener();
    },
    start() {
      store.refreshRecovery();
      if (
        !store.active ||
        value.pending ||
        value.uncertain ||
        value.inventoryReceipt ||
        value.inventoryReadBlocked
      )
        return undefined;
      submission = Symbol();
      store.update((previous) => ({ ...previous, pending: true }));
      return submission;
    },
    isCurrent: (attempt) => store.active && submission === attempt,
    finish(attempt) {
      if (attempt !== undefined && submission !== attempt) return;
      submission = undefined;
      store.update((previous) => (previous.pending ? { ...previous, pending: false } : previous));
    },
  };
  function readRecovery() {
    if (store.recovery) {
      const originals = store.recovery.keys.length
        ? store.recovery.keys.map(readInventoryCommand)
        : [{ status: 'unknown' as const, request: undefined }];
      const blocked = originals.some((original) => !!original && !original.request);
      const receipt = originals.find(
        (original) => original?.request?.tradeScope === store.recovery!.scope,
      )?.request?.commandId;
      const inventoryReceipt = blocked ? value.inventoryReceipt : receipt;
      if (value.inventoryReadBlocked !== blocked || value.inventoryReceipt !== inventoryReceipt) {
        value = { ...value, inventoryReadBlocked: blocked, inventoryReceipt };
        return true;
      }
    }
    return false;
  }
  stores.set(key, store);
  return store;
}
/** One draft and submission guard for the Inventory and person views of the same offer. */
export function useTradeDraft(key: string, offers: OfferRevisions, recovery?: InventoryRecovery) {
  const store = tradeDraftStore(key, offers);
  store.configureRecovery(recovery);
  const state = useSyncExternalStore(store.subscribe, store.getSnapshot);
  const field = <K extends keyof typeof state>(name: K, next: SetStateAction<(typeof state)[K]>) =>
    store.update((previous) => ({
      ...previous,
      [name]: typeof next === 'function' ? next(previous[name]) : next,
    }));
  return {
    ...state,
    setDraft: (next: SetStateAction<TradeDraft | undefined>) => field('draft', next),
    setReviewed: (next: SetStateAction<Record<string, number>>) => field('reviewed', next),
    setUncertain: (next: SetStateAction<boolean>) => field('uncertain', next),
    syncRecovery: store.refreshRecovery,
    start: store.start,
    isCurrent: store.isCurrent,
    finish: store.finish,
  };
}

/** Exact pending-command changes notify only the trade views reading that owner. */
export function refreshTradeInventoryRecovery(key: string) {
  for (const store of stores.values())
    if (store.active && store.recovery?.keys.includes(key)) store.refreshRecovery();
}

/** Inventory owns this exact receipt; reviewing trade terms cannot release it. */
export function retainTradeInventoryReceipt(scope: string, commandId: string) {
  const store = tradeDraftStore('open-legend:action-draft:trade:' + scope, []);
  store.update((value) => ({ ...value, inventoryReceipt: commandId }));
}

/** Compare the exact submitted terms, not labels or whichever proposal is now visible.
 * A known successful receipt ends only those edits; later quantities, pins or terms stay.
 * This comparison grants no execution and never reconstructs a saved command to send. */
function isSubmittedTradeDraft(draft: TradeDraft | undefined, command: unknown): boolean {
  if (!draft || !command || typeof command !== 'object') return false;
  const submitted = command as Partial<CommandInput>;
  if (
    submitted.type !== 'handover' ||
    submitted.handoverOperation !== (draft.prior ? 'counter' : 'offer') ||
    submitted.offerId !== draft.prior?.id ||
    submitted.expectedOfferRevision !== draft.prior?.revision
  )
    return false;
  const sameLots = (drafts: TradeDraftLot[], lots: CommandInput['offeredItems']) =>
    Array.isArray(lots) &&
    drafts.length === lots.length &&
    drafts.every(({ lot, quantity }, index) => {
      const sent = lots[index];
      // Invalid/intermediate text is a new edit, even when Number(text) could parse it.
      return (
        !!sent &&
        /^\d+$/.test(quantity.trim()) &&
        Number(quantity.trim()) === sent.quantity &&
        lot.id === sent.itemId &&
        lot.revision === sent.expectedRevision &&
        lot.placementRevision === sent.placementRevision &&
        lot.contentsRevision === sent.expectedContentsRevision
      );
    });
  const terms = draft.constructionUse?.terms,
    sentTerms = submitted.constructionUse;
  const sameTerms =
    (!terms && !sentTerms) ||
    (!!terms &&
      !!sentTerms &&
      terms.operation === sentTerms.operation &&
      terms.expiresAt === sentTerms.expiresAt &&
      !!sentTerms.site &&
      (Object.keys(terms.site) as Array<keyof typeof terms.site>).every(
        (key) => terms.site[key] === sentTerms.site[key],
      ));
  return (
    sameLots(draft.give, submitted.offeredItems) &&
    sameLots(draft.receive, submitted.requestedItems ?? []) &&
    sameTerms
  );
}
export function prepareTradeInventoryReceiptResolution(
  request: PendingCommand,
  result: ApiResult,
  recovered = false,
) {
  const { tradeScope: scope, commandId } = request;
  if (!scope) throw new Error('The original trade request has no current recipient scope.');
  const key = 'open-legend:action-draft:trade:' + scope;
  const store = tradeDraftStore(key, []);
  const current = store.getSnapshot();
  if (current.inventoryReceipt && current.inventoryReceipt !== commandId)
    throw new Error('Another trade is still being confirmed.');
  const resolvedDraft = (draft: TradeDraft | undefined) =>
    result.ok && isSubmittedTradeDraft(draft, request.command) ? undefined : draft;
  return () => {
    // An old Inventory component may still await its network promise. Once the
    // exact receipt and cleanup are confirmed, that obsolete continuation no
    // longer owns the shared pending state or any later trade draft.
    if (recovered) store.finish();
    store.update((value) =>
      value.inventoryReceipt === commandId || value.inventoryReceipt === undefined
        ? {
            ...value,
            draft: resolvedDraft(value.draft),
            inventoryReceipt: undefined,
            uncertain: false,
          }
        : value,
    );
  };
}
