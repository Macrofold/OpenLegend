import { useSimulationClock, GameDeadline, EventTime } from './event-time';
import { useEffect, useId, useMemo, useRef, useState, type ComponentProps } from 'react';
import {
  hideRequestedLot,
  useTradeDraft,
  type TradeDraft,
  type TradeDraftLot,
} from '../trade-drafts';
import type {
  ActionOption,
  ApiResult,
  GameView,
  InventoryItemView,
  ItemTradeView,
  ItemTradeSummary,
  TradeLotView,
  TradeDisclosuresPage,
} from '@open-legend/protocol';
import { Button, IconButton, TextTooltip } from '../design-system/components';
import { Portrait } from '../design-system/portrait';
import { ItemIllustration } from '../design-system/item-illustration';
import { InventoryQuantity, exactQuantity } from './inventory-controls';
import { InventoryCollection } from './inventory-collection';
import { useInventoryCollection } from './use-inventory-collection';
import { ConversationThread } from './conversation';
import type { InventoryCommandOperations, InventoryCommandRecovery } from './use-inventory-command';
import { postContactRead } from '../api';
import { LoadingIndicator } from '../design-system/loading';
import './inventory.css';
import './item-trade.css';

export type TradeNegotiationTarget = {
  element: HTMLElement;
  person: { id: string; name: string; communicationReference?: string };
};
export const itemTradeTitle = (trade: Pick<ItemTradeSummary, 'labels' | 'personName'>) =>
  `${trade.labels.title} with ${trade.personName}`;
type TradeContext = Pick<
  GameView,
  'worldId' | 'saveTimeline' | 'access' | 'conversation' | 'historyEpoch'
> & {
  player: Pick<
    GameView['player'],
    'id' | 'inventoryRevision' | 'inventoryReadRevision' | 'canUseInventory' | 'portrait'
  >;
  entities: Array<Pick<GameView['entities'][number], 'id' | 'portrait'>>;
};
const entry = (lot: TradeLotView, quantity = String(lot.quantity)): TradeDraftLot => ({
  lot,
  quantity,
});
const pins = ({ lot, quantity }: TradeDraftLot) => ({
  itemId: lot.id,
  quantity: exactQuantity(quantity, lot.quantity)!,
  expectedRevision: lot.revision,
  placementRevision: lot.placementRevision,
  expectedContentsRevision: lot.contentsRevision,
});
const sameReviewedLot = (left: TradeLotView, right: TradeLotView) =>
  left.id === right.id &&
  left.revision === right.revision &&
  left.placementRevision === right.placementRevision &&
  left.contentsRevision === right.contentsRevision;

const comparedOffer = (lot: TradeLotView | undefined) =>
  lot && JSON.stringify([lot.revision, lot.placementRevision, lot.contentsRevision]);

function recheckRequestedLot(
  row: TradeDraftLot,
  current: TradeLotView | undefined,
  disclosureEpoch: string | undefined,
): TradeDraftLot {
  if (row.needsReview) return row;
  if (
    current &&
    (!sameReviewedLot(row.lot, current) ||
      (exactQuantity(row.quantity, row.lot.quantity) !== undefined &&
        exactQuantity(row.quantity, current.quantity) === undefined))
  )
    return hideRequestedLot(row, true);
  if (
    disclosureEpoch &&
    row.disclosureEpoch === disclosureEpoch &&
    (!current || current.quantity === row.lot.quantity)
  )
    return row;
  return disclosureEpoch && current
    ? { ...row, lot: current, disclosureEpoch }
    : hideRequestedLot(row);
}

const unavailableLine = 'This item is no longer available on these terms. Remove it to continue.';

export function tradeLotFromInventory(item: InventoryItemView): TradeLotView {
  const quantity = item.group?.representativeQuantity ?? item.quantity;
  const transferable =
    item.group?.representativeAvailableQuantity ?? item.availableQuantity ?? quantity;
  return {
    id: item.id,
    icon: item.icon,
    art: item.art,
    name: item.name,
    label: item.name,
    description: item.description,
    quantity,
    ...(transferable < quantity ? { transferQuantity: transferable } : {}),
    revision: item.revision,
    placementRevision: item.placementRevision,
    contentsRevision: item.container?.revision,
    whole: !!item.container || !!item.individual,
    unitValue: item.unitValue,
  };
}

type Side = 'give' | 'receive';
type Baskets = Record<Side, TradeDraftLot[]>;
const sides: Side[] = ['give', 'receive'];
const termSignature = (item: TradeDraftLot) =>
  JSON.stringify([
    item.quantity,
    item.lot.revision,
    item.lot.placementRevision,
    item.lot.contentsRevision,
    item.lot.label,
    item.lot.description,
    item.lot.unitValue,
  ]);

/** Compare only the terms already displayed to this viewer. Keep the button
 * mounted while a newly keyed outline plays its own presentation animation. */
function useTradeChanges(
  scope: string,
  identity: string,
  baskets: Baskets,
  read: ItemTradeView,
  offerRevision: number | undefined,
) {
  const { lines, revision } = useMemo(() => {
    const lines = new Map(
      sides.flatMap((side) =>
        baskets[side].map(
          (item) =>
            [
              JSON.stringify([side, item.lot.id]),
              { id: item.lot.id, label: item.lot.label, signature: termSignature(item) },
            ] as const,
        ),
      ),
    );
    return {
      lines,
      revision: JSON.stringify([...lines].map(([key, { signature }]) => [key, signature])),
    };
  }, [baskets]);
  const [last, setLast] = useState(() => ({
    scope,
    identity,
    revision,
    lines,
    read,
    offerRevision,
    serial: 0,
    marks: new Map<string, number>(),
    removed: undefined as
      | { serial: number; labels: Array<{ id: string; label: string }>; withheld: boolean }
      | undefined,
  }));
  if (
    last.scope === scope &&
    last.identity === identity &&
    last.revision === revision &&
    last.read === read &&
    last.offerRevision === offerRevision
  )
    return last;
  const serial = last.serial + 1;
  const same = last.scope === scope;
  const reread = last.read !== read;
  const labelStillShown = ({ id, label }: { id: string; label: string }) => {
    const matches = (lot: TradeLotView) => lot.id === id && lot.label === label;
    return read.ownLots.some(matches) || read.knownLots.some(matches);
  };
  const marks = new Map<string, number>();
  if (same)
    for (const [key, line] of lines) {
      if (last.lines.get(key)?.signature !== line.signature) marks.set(key, serial);
      else if (last.marks.has(key)) marks.set(key, last.marks.get(key)!);
    }
  let removed: typeof last.removed;
  if (same && last.identity === identity) {
    const missing = [...last.lines].filter(([key]) => !lines.has(key)).map(([, line]) => line);
    if (missing.length) {
      // A newly revised offer may name its immediately preceding displayed
      // terms. An unchanged revision supplies no new authority for hidden rows.
      const revised = last.offerRevision !== offerRevision;
      const labels = missing.filter(
        (line) => line.label && (!reread || revised || labelStillShown(line)),
      );
      removed = { serial, labels, withheld: labels.length < missing.length };
    } else if (last.removed && last.revision === revision && last.offerRevision === offerRevision) {
      const labels = reread ? last.removed.labels.filter(labelStillShown) : last.removed.labels;
      removed = {
        ...last.removed,
        labels,
        withheld: last.removed.withheld || labels.length < last.removed.labels.length,
      };
    }
  }
  const next = { scope, identity, revision, lines, read, offerRevision, serial, marks, removed };
  setLast(next);
  return next;
}

function higherEstimate(baskets: Baskets): Side | undefined {
  if (!baskets.give.length || !baskets.receive.length) return undefined;
  let unit: string | undefined;
  function total(items: TradeDraftLot[]) {
    let amount = 0;
    for (const { lot, quantity } of items) {
      const estimate = lot.unitValue;
      const count = exactQuantity(quantity, lot.quantity);
      if (
        !estimate?.unit ||
        (unit !== undefined && unit !== estimate.unit) ||
        !Number.isFinite(estimate.amount) ||
        estimate.amount < 0 ||
        count === undefined
      )
        return undefined;
      unit = estimate.unit;
      amount += estimate.amount * count;
    }
    return Number.isFinite(amount) ? amount : undefined;
  }
  const give = total(baskets.give);
  const receive = total(baskets.receive);
  if (give === undefined || receive === undefined) return undefined;
  if (receive < 0.7 * give) return 'give';
  if (give < 0.7 * receive) return 'receive';
  return undefined;
}

/** One selected pane owns its details. Same-owner refresh keeps the draft and
 * reading position; only current permitted results enable native submission. */
export function ItemTrade(
  props: Omit<
    ComponentProps<typeof ItemTradeDetails>,
    'trade' | 'draftState' | 'tradeCurrent' | 'refreshTrade'
  > & {
    trade: ItemTradeSummary;
  },
) {
  const { trade, view, connected, ownItemId, visible = true } = props;
  const draftState = useTradeDraft('open-legend:action-draft:trade:' + trade.scope, trade.offers, {
    keys: props.inventoryRequestKeys,
    scope: trade.scope,
  });
  const ownDraftItemIds = [...new Set(draftState.draft?.give.map((row) => row.lot.id))].sort();
  const available = visible && connected;
  const [availability, setAvailability] = useState({ available, revision: 0 });
  if (availability.available !== available)
    setAvailability({ available, revision: availability.revision + 1 });
  const [refresh, setRefresh] = useState(0);
  const privacy = JSON.stringify([trade.scope, view.historyEpoch, view.access?.scope]);
  // This detail read shows holdings and personally received terms while the
  // signed contact is present. The command owner checks reach at execution.
  const key = JSON.stringify([
    privacy,
    trade.revision,
    trade.personName,
    ownItemId,
    ownDraftItemIds,
    view.player.inventoryRevision,
    ownDraftItemIds.length ? view.player.inventoryReadRevision.details[1] : undefined,
    view.player.canUseInventory,
    availability.revision,
    refresh,
  ]);
  const [result, setResult] = useState<{
    key: string;
    privacy: string;
    trade?: ItemTradeView;
    error?: string;
  }>();
  const currentKey = useRef<string | null>(null);
  currentKey.current = available ? key : null;
  useEffect(() => {
    if (!available) return;
    const controller = new AbortController();
    void postContactRead<{ ok: boolean; trade?: ItemTradeView; message?: string }>(
      '/api/trade',
      { personId: trade.personId, ownItemId, ownDraftItemIds },
      [trade.personId],
      controller.signal,
    )
      .then((reply) => {
        if (controller.signal.aborted || currentKey.current !== key) return;
        setResult({
          key,
          privacy,
          ...(reply.ok && reply.trade
            ? { trade: reply.trade }
            : { error: reply.message ?? 'These offers are unavailable. Refresh to try again.' }),
        });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || currentKey.current !== key) return;
        setResult((previous) => ({
          key,
          privacy,
          ...(previous?.privacy === privacy ? { trade: previous.trade } : {}),
          error: error instanceof Error ? error.message : 'These offers could not be read.',
        }));
      });
    return () => controller.abort();
  }, [key, available]);
  const displayed = result?.privacy === privacy ? result : undefined;
  const current = available && displayed?.key === key && !!displayed.trade && !displayed.error;
  return (
    <>
      {!displayed?.trade && (props.showHeading !== false || props.onClose) && (
        <div className="ol-inventory-toolbar">
          {props.showHeading !== false && <h3 className="ol-heading">{itemTradeTitle(trade)}</h3>}
          {props.onClose && (
            <Button variant="quiet" onPress={props.onClose}>
              Close
            </Button>
          )}
        </div>
      )}
      <LoadingIndicator active={available && result?.key !== key} label="Reading current offers" />
      {displayed?.error && (
        <p role="status">
          {displayed.error}{' '}
          <Button
            variant="quiet"
            disabled={!available}
            onPress={() => setRefresh((value) => value + 1)}
          >
            Refresh
          </Button>
        </p>
      )}
      {displayed?.trade && (
        <ItemTradeDetails
          key={privacy}
          {...props}
          trade={displayed.trade}
          draftState={draftState}
          tradeCurrent={!!current}
          refreshTrade={() => setRefresh((value) => value + 1)}
        />
      )}
    </>
  );
}

function ItemTradeDetails({
  trade,
  draftState,
  view,
  connected: inventoryConnected,
  tradeCurrent: connected,
  refreshTrade,
  command,
  selected,
  initialQuantity,
  recovery,
  endingRecovery,
  inventoryBusy = false,
  onNegotiationTarget,
  onClose,
  onChooseRecipient,
  visible = true,
  showHeading = true,
}: {
  trade: ItemTradeView;
  draftState: ReturnType<typeof useTradeDraft>;
  visible?: boolean;
  showHeading?: boolean;
  view: TradeContext;
  connected: boolean;
  tradeCurrent: boolean;
  refreshTrade(): void;
  command(action: ActionOption): Promise<ApiResult>;
  selected?: TradeLotView;
  /** Exact own stock selected at the Inventory entry, even if its old display is stale. */
  ownItemId?: string;
  initialQuantity?: string;
  inventoryRequestKeys: string[];
  recovery: InventoryCommandRecovery;
  endingRecovery: InventoryCommandOperations;
  inventoryBusy?: boolean;
  onNegotiationTarget?(target: TradeNegotiationTarget, clear?: boolean): void;
  onClose?(): void;
  onChooseRecipient?(): void;
}) {
  const { seconds: simTime, paused } = useSimulationClock();
  const fieldId = useId(),
    labels = trade.labels;
  const {
    draft,
    reviewed,
    uncertain,
    inventoryReceipt,
    inventoryReadBlocked,
    pending,
    setDraft,
    setReviewed,
    setUncertain,
    syncRecovery,
    start,
    isCurrent,
    finish,
  } = draftState;
  const [message, setMessage] = useState('');
  const [chosenOffer, setChosenOffer] = useState<string>();
  const [inventoryChoice, setInventoryChoice] = useState<InventoryItemView>();
  const [editingLot, setEditingLot] = useState<{ side: 'give' | 'receive'; id: string }>();
  const [reviewCurrent, setReviewCurrent] = useState(false);
  const [requestsOpen, setRequestsOpen] = useState(false);
  const disclosureEpoch = view.historyEpoch;
  const alive = useRef(true),
    workspace = useRef<HTMLElement>(null),
    negotiation = useRef<HTMLDivElement>(null);
  const privateOwner = JSON.stringify([
    view.worldId,
    view.player.id,
    view.access?.privateDraftScope,
    view.saveTimeline,
  ]);
  const stock = useInventoryCollection({
    initialId: view.player.id,
    scope: view.access?.scope ?? trade.scope,
    displayOwner: privateOwner,
    disclosureRevision: view.player.inventoryReadRevision.disclosure,
    revisionKey: JSON.stringify([
      view.player.inventoryRevision,
      view.player.inventoryReadRevision.details,
      view.player.canUseInventory,
    ]),
    visible,
    connected: inventoryConnected,
    expectedRootId: view.player.id,
  });
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    if (!visible || !negotiation.current || !onNegotiationTarget) return;
    const target = {
      element: negotiation.current,
      person: { id: trade.personId, name: trade.personName },
    };
    onNegotiationTarget(target);
    return () => onNegotiationTarget(target, true);
  }, [onNegotiationTarget, trade.scope, trade.personId, trade.personName, visible]);
  useEffect(() => {
    if (
      trade.offers.some((offer) => reviewed[offer.id] === undefined) ||
      Object.keys(reviewed).some((id) => !trade.offers.some((offer) => offer.id === id))
    )
      setReviewed((value) =>
        Object.fromEntries(
          trade.offers.map((offer) => [offer.id, value[offer.id] ?? offer.revision]),
        ),
      );
  }, [trade.offers, reviewed, setReviewed]);
  const prior = draft?.prior && trade.offers.find((offer) => offer.id === draft.prior!.id);
  const offer =
    prior ??
    trade.offers.find((value) => value.id === chosenOffer) ??
    trade.offers.find((value) => value.incoming) ??
    trade.offers[0];
  const stale =
    !!draft && (draft.prior ? !prior || prior.revision !== draft.prior.revision : !!offer);
  const requested = useMemo(() => {
    if (!draft) return [];
    const reviewedOffer = !stale && prior?.incoming ? prior.receive : [];
    return draft.receive.map((row) => {
      // A fresh, exact visible term may independently support the selection.
      // Missing from a compact view does not mean the item was removed.
      const lot =
        reviewedOffer.find((lot) => lot.id === row.lot.id) ??
        trade.knownLots.find((lot) => lot.id === row.lot.id);
      const alreadyCompared =
        row.disclosureEpoch === disclosureEpoch &&
        lot &&
        !sameReviewedLot(row.lot, lot) &&
        comparedOffer(lot) === row.comparedOffer;
      return recheckRequestedLot(
        row,
        !connected || alreadyCompared ? undefined : lot,
        disclosureEpoch,
      );
    });
  }, [draft, connected, disclosureEpoch, prior, stale, trade.knownLots]);
  const requestIsAuthorized = (row: TradeDraftLot) =>
    !row.needsReview && !!disclosureEpoch && row.disclosureEpoch === disclosureEpoch;
  function recheckDisclosedChoices(lots: TradeLotView[]) {
    if (!draft) return;
    const receive = draft.receive.map((row) => {
      const known = lots.find((lot) => lot.id === row.lot.id);
      return known ? recheckRequestedLot(row, known, disclosureEpoch) : row;
    });
    if (draft.receive.some((row, index) => row !== receive[index]))
      setDraft((value) => (value === draft ? { ...value, receive } : value));
  }
  const editingDraft = !!draft && !reviewCurrent;
  const changed =
    !!offer && reviewed[offer.id] !== undefined && reviewed[offer.id] !== offer.revision;
  const writeBlocked =
    inventoryBusy ||
    pending ||
    !!recovery.pending ||
    !!inventoryReceipt ||
    inventoryReadBlocked ||
    uncertain;
  const blocked = !connected || writeBlocked;
  const transferBlocked = blocked || !view.player.canUseInventory;
  const ownStock = useMemo(() => {
    const lots = new Map<string, TradeLotView>();
    if (stock.current)
      for (const item of stock.page?.items ?? []) lots.set(item.id, tradeLotFromInventory(item));
    for (const lot of trade.ownLots) lots.set(lot.id, lot);
    for (const lot of trade.reviewedOwnLots) lots.set(lot.id, lot);
    return lots;
  }, [stock.current, stock.page, trade.ownLots, trade.reviewedOwnLots]);
  // Only the accepted read for this exact basket can establish that an
  // offered item is no longer available, regardless of the inventory page.
  const reviewedStock = useMemo(
    () => new Map(trade.reviewedOwnLots.map((lot) => [lot.id, lot])),
    [trade.reviewedOwnLots],
  );
  const offered = useMemo(() => {
    if (!draft) return [];
    if (!connected || !view.access?.controlling) return draft.give;
    return draft.give.map((row) => {
      if (row.needsReview) return row;
      const current = reviewedStock.get(row.lot.id);
      const wasTransferable = exactQuantity(
        row.quantity,
        row.lot.transferQuantity ?? row.lot.quantity,
      );
      if (
        !current ||
        !sameReviewedLot(row.lot, current) ||
        (wasTransferable !== undefined &&
          exactQuantity(row.quantity, current.transferQuantity ?? current.quantity) === undefined)
      )
        return { ...row, needsReview: true as const };
      return row;
    });
  }, [draft, connected, view.access?.controlling, reviewedStock]);
  useEffect(() => {
    if (
      draft &&
      (draft.give.some((row, i) => row !== offered[i]) ||
        draft.receive.some((row, i) => row !== requested[i]))
    )
      setDraft((value) =>
        value === draft ? { ...value, give: offered, receive: requested } : value,
      );
  }, [draft, offered, requested, setDraft]);
  const ownLimits = (lot: TradeLotView): TradeLotView => {
    const current = ownStock.get(lot.id);
    return current &&
      sameReviewedLot(lot, current) &&
      (current.quantity !== lot.quantity || current.transferQuantity !== lot.transferQuantity)
      ? { ...lot, quantity: current.quantity, transferQuantity: current.transferQuantity }
      : lot;
  };
  function validLot(value: TradeDraftLot, lot: TradeLotView, transferable: boolean) {
    const amount = exactQuantity(
      value.quantity,
      transferable ? (lot.transferQuantity ?? lot.quantity) : lot.quantity,
    );
    return amount !== undefined && (!lot.whole || amount === lot.quantity);
  }
  const givesNeedReview = offered.some((row) => row.needsReview);
  const canShowGive = (row: TradeDraftLot) => validLot(row, ownLimits(row.lot), false);
  const canTransferGive = (row: TradeDraftLot) => validLot(row, ownLimits(row.lot), true);
  const giveHeld = draft?.give.some((row) => canShowGive(row) && !canTransferGive(row));
  const valid =
    !!draft?.give.length &&
    !givesNeedReview &&
    draft.give.every(canTransferGive) &&
    requested.every((row) => requestIsAuthorized(row) && validLot(row, row.lot, false)) &&
    draft.give.length + draft.receive.length <= trade.maximumLots &&
    (!draft.constructionUse || draft.give.length === 1) &&
    (!trade.giftOnly || (!draft.prior && !draft.receive.length && !draft.constructionUse));
  function draftFrom(value?: ItemTradeView['offers'][number]): TradeDraft {
    return {
      give:
        value?.give.map((lot) => entry(ownLimits(lot), String(lot.quantity))) ??
        (selected ? [entry(selected, initialQuantity)] : []),
      receive: value?.receive.map((lot) => ({ ...entry(lot), disclosureEpoch })) ?? [],
      ...(value ? { prior: { id: value.id, revision: value.revision } } : {}),
      ...(value?.constructionUse ? { constructionUse: value.constructionUse } : {}),
    };
  }
  // Choosing a recipient from Inventory already chose an exact lot and quantity.
  // Seed that draft once, even if the inventory page changes before the contact read returns.
  const prefillHandled = useRef(false);
  useEffect(() => {
    if (!selected || prefillHandled.current) return;
    prefillHandled.current = true;
    if (!offer && !draft)
      setDraft((value) => value ?? { give: [entry(selected, initialQuantity)], receive: [] });
  }, [selected, initialQuantity, offer, draft, setDraft]);
  function begin(value?: ItemTradeView['offers'][number]) {
    setReviewCurrent(false);
    setDraft(draftFrom(value));
    setEditingLot(undefined);
    setMessage('');
  }
  function add(lot: TradeLotView, side: 'give' | 'receive', quantity?: string) {
    const canEdit = side === 'give' ? inventoryConnected : connected;
    if (!canEdit || writeBlocked || reviewCurrent) return;
    const checked = side === 'give' ? offered : requested;
    if (checked.some((row) => row.lot.id === lot.id && row.needsReview)) {
      setMessage(unavailableLine);
      return;
    }
    const current = draft ?? draftFrom(offer);
    if (
      !current[side].some((item) => item.lot.id === lot.id) &&
      current.give.length + current.receive.length >= trade.maximumLots
    ) {
      setMessage(
        `An offer can include up to ${trade.maximumLots} item lots. Remove one before adding another.`,
      );
      return;
    }
    setDraft((value) => {
      // Selecting stock during negotiation edits the current proposal rather than
      // dropping its other basket or creating a competing offer.
      const next = value ?? current;
      const existing = next[side].find((item) => item.lot.id === lot.id);
      if (existing?.needsReview) return next;
      const has = !!existing;
      const previousOffer = !stale && prior?.incoming ? prior.receive : [];
      const fromRead =
        side === 'receive'
          ? {
              lot,
              disclosureEpoch,
              comparedOffer: comparedOffer(
                previousOffer.find((entry) => entry.id === lot.id) ??
                  trade.knownLots.find((entry) => entry.id === lot.id),
              ),
              needsReview: undefined,
            }
          : { lot };
      return {
        ...next,
        [side]: has
          ? next[side].map((item) =>
              item.lot.id === lot.id
                ? { ...item, ...fromRead, quantity: quantity ?? item.quantity }
                : item,
            )
          : [
              ...next[side],
              { ...entry(lot, quantity ?? String(lot.whole ? lot.quantity : 1)), ...fromRead },
            ],
      };
    });
  }
  function closeLotEditor() {
    const slot = workspace.current?.querySelector<HTMLButtonElement>(
      '.ol-trade-slot[aria-pressed="true"]',
    );
    setEditingLot(undefined);
    slot?.focus({ preventScroll: true });
  }
  function refreshDraft() {
    refreshTrade();
    stock.refresh();
  }
  async function send(action: ActionOption) {
    if (transferBlocked || !action.enabled) return;
    const attempt = start();
    if (!attempt) return;
    setMessage('');
    const focusOwner = workspace.current;
    focusOwner?.focus({ preventScroll: true });
    try {
      const result = await command(action);
      if (!isCurrent(attempt)) return;
      if (alive.current) setMessage(result.message);
      if (['unconfirmed', 'expired', 'idempotency-conflict'].includes(result.code)) {
        // The one command owner retains before sending. A competing owner's
        // refused dispatch sent nothing; only a retained original needs recovery.
        const original = syncRecovery();
        if (original.inventoryReceipt || original.inventoryReadBlocked) setUncertain(true);
      }
      if (
        result.ok &&
        action.command.handoverOperation === 'counter' &&
        action.command.offerId &&
        action.command.expectedOfferRevision !== undefined
      ) {
        const id = action.command.offerId,
          revision = action.command.expectedOfferRevision + 1;
        setReviewed((value) => ({ ...value, [id]: revision }));
        // The shared receipt owner ended the submitted edits, or retained genuinely
        // newer ones. This late local continuation must not rewrite their prior pin.
      }
    } catch (error) {
      if (!isCurrent(attempt)) return;
      if (alive.current) setMessage(error instanceof Error ? error.message : String(error));
      const original = syncRecovery();
      if (original.inventoryReceipt || original.inventoryReadBlocked) setUncertain(true);
    } finally {
      const current = isCurrent(attempt);
      finish(attempt);
      if (alive.current && current)
        requestAnimationFrame(() => {
          if (
            alive.current &&
            focusOwner?.isConnected &&
            focusOwner.getClientRects().length &&
            document.activeElement === focusOwner
          )
            focusOwner.querySelector<HTMLButtonElement>('button:not(:disabled)')?.focus();
        });
    }
  }
  function submit() {
    if (!draft || !valid || stale) return;
    void send({
      id: 'trade-draft-' + trade.personId,
      label: 'Agree',
      enabled: !transferBlocked,
      command: {
        type: 'handover',
        handoverOperation: draft.prior ? 'counter' : 'offer',
        targetId: trade.personId,
        offeredItems: draft.give.map((row) => pins({ ...row, lot: ownLimits(row.lot) })),
        requestedItems: requested.map(pins),
        ...(draft.constructionUse ? { constructionUse: draft.constructionUse.terms } : {}),
        ...(draft.prior
          ? { offerId: draft.prior.id, expectedOfferRevision: draft.prior.revision }
          : {}),
      },
    });
  }
  function showItems() {
    if (!draft?.give.length || givesNeedReview || !draft.give.every(canShowGive)) return;
    void send({
      id: 'trade-show-' + trade.personId,
      label: 'Show items',
      enabled: !transferBlocked,
      command: {
        type: 'handover',
        handoverOperation: 'show',
        targetId: trade.personId,
        offeredItems: draft.give.map((row) => pins({ ...row, lot: ownLimits(row.lot) })),
      },
    });
  }
  const baskets = useMemo(
    () =>
      (editingDraft && draft ? { give: offered, receive: requested } : undefined) ?? {
        give: offer?.give.map((lot) => entry(lot)) ?? [],
        receive: offer?.receive.map((lot) => entry(lot)) ?? [],
      },
    [editingDraft, draft, offered, offer, requested],
  );
  const changes = useTradeChanges(
    JSON.stringify([
      trade.scope,
      view.access?.scope,
      view.historyEpoch,
      view.player.inventoryReadRevision.disclosure,
    ]),
    JSON.stringify(
      editingDraft ? ['draft', draft?.prior?.id, draft?.prior?.revision] : ['offer', offer?.id],
    ),
    baskets,
    trade,
    editingDraft ? undefined : offer?.revision,
  );
  const higherSide = useMemo(
    () => (editingDraft && givesNeedReview ? undefined : higherEstimate(baskets)),
    [baskets, editingDraft, givesNeedReview],
  );
  const editing =
    editingLot && baskets[editingLot.side].find((item) => item.lot.id === editingLot.id);
  const editingUnavailable =
    !!editing &&
    editingDraft &&
    (editing.needsReview || (editingLot?.side === 'receive' && !requestIsAuthorized(editing)));
  const editingStock = editing && editingLot?.side === 'give' ? ownLimits(editing.lot) : undefined;
  const counterpartPortrait = view.entities.find(
    (person) => person.id === trade.personId,
  )?.portrait;
  const lotRows = (side: Side) => {
    const entries = baskets[side];
    return (
      <section
        className="ol-trade-basket"
        aria-label={side === 'give' ? labels.give : labels.receive}
      >
        <h4 className="ol-trade-basket-heading ol-eyebrow">
          <Portrait
            art={side === 'give' ? view.player.portrait : counterpartPortrait}
            head
            size={24}
          />
          <span>{side === 'give' ? labels.give : labels.receive}</span>
        </h4>
        {!editingDraft && offer && (
          <p className="ol-trade-agreement">
            {side === 'give'
              ? offer.incoming
                ? 'Review and agree'
                : 'You agreed'
              : offer.incoming
                ? `${trade.personName} agreed`
                : 'Awaiting agreement'}
          </p>
        )}
        <ul>
          {entries.map((item) => {
            const hidden = editingDraft && side === 'receive' && !requestIsAuthorized(item);
            if (hidden || (editingDraft && item.needsReview))
              return (
                <li key={item.lot.id}>
                  <Button
                    className="ol-trade-slot ol-trade-slot-unavailable"
                    variant="quiet"
                    aria-label={
                      hidden
                        ? 'Unavailable requested item. Open details to remove it.'
                        : `${item.lot.label}, unavailable. Open details to remove it.`
                    }
                    aria-pressed={editingLot?.side === side && editingLot.id === item.lot.id}
                    disabled={pending}
                    onPress={() => setEditingLot({ side, id: item.lot.id })}
                  >
                    {!hidden && (
                      <ItemIllustration
                        art={item.lot.art}
                        icon={item.lot.icon}
                        label={item.lot.name}
                        size={40}
                        fallbackSize={24}
                        nativeSize
                      />
                    )}
                    {hidden ? (
                      'Unavailable'
                    ) : (
                      <span className="ol-trade-slot-quantity">{item.quantity}</span>
                    )}
                  </Button>
                </li>
              );
            const mark = changes.marks.get(JSON.stringify([side, item.lot.id]));
            return (
              <li key={item.lot.id}>
                <TextTooltip text={item.lot.label}>
                  <Button
                    className="ol-trade-slot"
                    variant="quiet"
                    aria-label={`${item.lot.label}, ${item.quantity}${mark === undefined ? '' : ', changed'}`}
                    aria-pressed={editingLot?.side === side && editingLot.id === item.lot.id}
                    disabled={pending}
                    onPress={() => setEditingLot({ side, id: item.lot.id })}
                  >
                    <ItemIllustration
                      art={item.lot.art}
                      icon={item.lot.icon}
                      label={item.lot.name}
                      size={40}
                      fallbackSize={24}
                      nativeSize
                    />
                    <span className="ol-trade-slot-quantity">{item.quantity}</span>
                    {mark !== undefined && (
                      <span key={mark} aria-hidden="true" className="ol-trade-change-outline">
                        <span className="ol-trade-change-label">Changed</span>
                      </span>
                    )}
                  </Button>
                </TextTooltip>
              </li>
            );
          })}
          {Array.from({ length: Math.max(0, 10 - entries.length) }, (_, index) => (
            <li key={`empty-${index}`} className="ol-trade-slot-empty" aria-hidden="true" />
          ))}
        </ul>
      </section>
    );
  };
  const speech = view.conversation.filter(
    (line) => line.speakerId === trade.personId || line.speakerId === view.player.id,
  );
  return (
    <section
      ref={workspace}
      tabIndex={-1}
      className="ol-item-trade ol-trade-workspace"
      data-heading={showHeading || undefined}
      aria-label={itemTradeTitle(trade)}
    >
      {showHeading && (
        <header className="ol-trade-heading">
          <h3 className="ol-heading t-panel-title">
            <Portrait art={counterpartPortrait} head size={40} />
            <span>{itemTradeTitle(trade)}</span>
          </h3>
          {(onChooseRecipient || onClose) && (
            <div className="ol-trade-heading-actions">
              {onChooseRecipient && (
                <IconButton
                  icon="ui.people"
                  label="Choose another person"
                  disabled={pending}
                  onPress={onChooseRecipient}
                />
              )}
              {onClose && <IconButton icon="ui.close" label="Close trade" onPress={onClose} />}
            </div>
          )}
        </header>
      )}
      <div className="ol-trade-layout">
        <div className="ol-trade-inventory">
          <InventoryCollection
            side="belongings"
            compact
            title="Your inventory"
            state={stock}
            selectedId={inventoryChoice?.id}
            onSelectedAnchor={() => undefined}
            busy={pending}
            canMove={false}
            dropActive={false}
            selectionRole="choose"
            onNavigate={stock.navigate}
            onSelect={(item) => {
              setInventoryChoice(item);
              add(ownLimits(tradeLotFromInventory(item)), 'give');
            }}
            onContextMenu={(item) => setInventoryChoice(item)}
            onQuickMove={(item) => add(ownLimits(tradeLotFromInventory(item)), 'give')}
            onDragStart={(_item, event) => event.preventDefault()}
            onDragEnd={() => undefined}
            onDrop={(event) => event.preventDefault()}
          />
          {inventoryChoice?.container && (
            <Button
              size="sm"
              variant="quiet"
              disabled={!connected || pending}
              onPress={() => stock.navigate(inventoryChoice.id)}
            >
              Open {inventoryChoice.name}
            </Button>
          )}
          {selected && trade.ownLots.some((lot) => sameReviewedLot(lot, selected)) && (
            <Button
              size="sm"
              variant="quiet"
              disabled={blocked || reviewCurrent}
              onPress={() =>
                add(ownLimits(selected), 'give', initialQuantity ?? String(selected.quantity))
              }
            >
              Use {initialQuantity ?? selected.quantity} × {selected.label} in your offer
            </Button>
          )}
        </div>
        <div className="ol-trade-deal">
          {trade.offers.length > 1 && !draft && (
            <label htmlFor={fieldId + '-offer'}>
              Proposal
              <select
                id={fieldId + '-offer'}
                value={offer?.id ?? ''}
                onChange={(event) => {
                  setChosenOffer(event.target.value);
                  setDraft(undefined);
                }}
              >
                {trade.offers.map((value, index) => (
                  <option key={value.id} value={value.id}>
                    {value.incoming ? labels.incoming : labels.waiting} · {index + 1}
                  </option>
                ))}
              </select>
            </label>
          )}
          <div className="ol-trade-terms">
            {lotRows('give')}
            {lotRows('receive')}
          </div>
          {baskets.give.length > 0 && baskets.receive.length === 0 && (
            <p className="ol-caption">You’re offering a gift. You receive no items.</p>
          )}
          {baskets.receive.length > 0 && baskets.give.length === 0 && !editingDraft && (
            <p className="ol-caption">This is a gift for you.</p>
          )}
          {changes.removed && (
            <p key={changes.removed.serial} className="ol-trade-change-note" role="status">
              {!!changes.removed.labels.length &&
                `These terms no longer include ${changes.removed.labels.map(({ label }) => label).join(', ')}. `}
              {changes.removed.withheld &&
                (changes.removed.labels.length
                  ? 'Another removed item is unavailable.'
                  : 'An item was removed from these terms.')}
            </p>
          )}
          {higherSide && !(editingDraft && givesNeedReview) && (
            <p className="ol-trade-value-warning" role="status">
              The estimated values differ by more than 30%.{' '}
              {higherSide === 'give' ? 'Your side' : 'Their side'} is estimated higher.
            </p>
          )}
          {editing && editingLot && (
            <section
              className="ol-trade-lot-editor"
              aria-label={editingUnavailable ? 'Unavailable trade item' : editing.lot.label}
              onKeyDown={(event) => {
                if (
                  event.key !== 'Escape' ||
                  event.defaultPrevented ||
                  event.nativeEvent.isComposing
                )
                  return;
                event.preventDefault();
                event.stopPropagation();
                closeLotEditor();
              }}
            >
              {editingUnavailable && (
                <p>
                  {editing.needsReview
                    ? unavailableLine
                    : 'You can no longer review this item. Remove it or open its current disclosure.'}
                </p>
              )}
              {!editingUnavailable && (
                <>
                  <strong>{editing.lot.label}</strong>
                  <p className="ol-caption">{editing.lot.description}</p>
                </>
              )}
              {editingDraft ? (
                <>
                  {!editingUnavailable && (
                    <InventoryQuantity
                      label={`${editingLot.side === 'give' ? labels.giveQuantity : labels.receiveQuantity}: ${editing.lot.label}`}
                      value={editing.quantity}
                      maximum={editingStock?.quantity ?? editing.lot.quantity}
                      disabled={pending || editing.lot.whole}
                      onChange={(quantity) =>
                        setDraft((value) =>
                          value
                            ? {
                                ...value,
                                [editingLot.side]: value[editingLot.side].map((item) =>
                                  item.lot.id === editing.lot.id ? { ...item, quantity } : item,
                                ),
                              }
                            : value,
                        )
                      }
                    />
                  )}
                  {editingStock?.transferQuantity !== undefined && (
                    <p className="ol-caption">
                      {editingStock.transferQuantity} available to transfer.
                    </p>
                  )}
                  {editing.lot.whole && <p className="ol-caption">{labels.whole}</p>}
                  <Button
                    variant="quiet"
                    size="sm"
                    disabled={pending}
                    onPress={() => {
                      const side = editingLot.side;
                      setDraft((value) =>
                        value
                          ? {
                              ...value,
                              [side]: value[side].filter((item) => item.lot.id !== editing.lot.id),
                            }
                          : value,
                      );
                      setEditingLot(undefined);
                      setMessage('');
                    }}
                  >
                    {editingUnavailable && !editing.lot.name
                      ? 'Remove item'
                      : `Remove ${editing.lot.name}`}
                  </Button>
                </>
              ) : (
                <p>× {editing.quantity}</p>
              )}
              <Button variant="quiet" size="sm" onPress={closeLotEditor}>
                Close item details
              </Button>
            </section>
          )}
          {editingDraft && !trade.giftOnly && (
            <details
              className="ol-trade-request-details"
              open={requestsOpen}
              onToggle={(event) => setRequestsOpen(event.currentTarget.open)}
            >
              <summary>Add a requested item</summary>
              <TradeDisclosurePicker
                key={JSON.stringify([trade.scope, view.access?.scope, view.historyEpoch])}
                trade={trade}
                connected={connected}
                visible={visible && requestsOpen}
                disabled={blocked}
                add={(lot) => add(lot, 'receive')}
                onRead={recheckDisclosedChoices}
              />
            </details>
          )}
          {editingDraft && draft?.constructionUse && (
            <p>
              {draft.constructionUse.detail.replaceAll(
                '{minutes}',
                String(
                  Math.max(0, Math.ceil((draft.constructionUse.terms.expiresAt - simTime) / 60)),
                ),
              )}
            </p>
          )}
          {!!trade.contributionChoices?.length && editingDraft && draft && (
            <details className="ol-trade-use">
              <summary>Material use</summary>
              {trade.contributionChoices.map((choice) => (
                <Button
                  key={choice.id}
                  size="sm"
                  variant="quiet"
                  disabled={pending || draft.give.length !== 1}
                  onPress={() =>
                    setDraft((value) =>
                      value
                        ? {
                            ...value,
                            constructionUse: {
                              terms: {
                                ...choice.terms,
                                expiresAt: simTime + choice.durationSeconds,
                              },
                              detail: choice.detail,
                            },
                          }
                        : value,
                    )
                  }
                >
                  {choice.label}
                </Button>
              ))}
              {draft.constructionUse && (
                <Button
                  variant="quiet"
                  size="sm"
                  onPress={() =>
                    setDraft((value) => (value ? { ...value, constructionUse: undefined } : value))
                  }
                >
                  Remove material-use permission
                </Button>
              )}
            </details>
          )}
          {offer && !editingDraft && changed && (
            <p role="status" className="ol-caption">
              {labels.changed}
            </p>
          )}
          {offer && !editingDraft && Number.isFinite(offer.expiresAt) && (
            <GameDeadline at={offer.expiresAt} />
          )}
          {offer && draft && !stale && (
            <p className="ol-caption">Your edits replace the current offer when you agree.</p>
          )}
          {editingDraft && draft?.constructionUse && draft.give.length !== 1 && (
            <p role="status">
              Material-use permission applies to one offered item. Remove that permission to offer
              several items.
            </p>
          )}
          <div className="ol-actions ol-trade-decision">
            {reviewCurrent && draft ? (
              <>
                <Button
                  variant="primary"
                  disabled={blocked || !offer}
                  onPress={() => {
                    if (!offer) return;
                    setDraft({ ...draft, prior: { id: offer.id, revision: offer.revision } });
                    setReviewCurrent(false);
                    setEditingLot(undefined);
                  }}
                >
                  Keep edits
                </Button>
                <Button
                  variant="quiet"
                  disabled={pending}
                  onPress={() => {
                    setDraft(undefined);
                    setReviewCurrent(false);
                    setEditingLot(undefined);
                  }}
                >
                  Discard edits
                </Button>
              </>
            ) : draft ? (
              <>
                <Button variant="quiet" disabled={!connected || pending} onPress={refreshDraft}>
                  {labels.refresh}
                </Button>
                <Button
                  variant="primary"
                  busy={pending}
                  disabled={transferBlocked || !valid || stale}
                  onPress={submit}
                >
                  Agree
                </Button>
                {draft.give.length > 0 && (
                  <Button
                    variant="quiet"
                    disabled={transferBlocked || givesNeedReview || !draft.give.every(canShowGive)}
                    onPress={showItems}
                  >
                    Show items
                  </Button>
                )}
                {stale && offer && (
                  <Button
                    variant="quiet"
                    disabled={blocked}
                    onPress={() => {
                      setReviewCurrent(true);
                      setEditingLot(undefined);
                    }}
                  >
                    Review current offer
                  </Button>
                )}
                <Button variant="quiet" disabled={pending} onPress={() => setDraft(undefined)}>
                  Cancel edits
                </Button>
              </>
            ) : (
              <>
                {offer?.actions.map((action) => {
                  const end =
                    action.command.handoverOperation === 'withdraw' ||
                    action.command.handoverOperation === 'decline';
                  return (
                    <div key={action.id}>
                      <Button
                        variant={
                          action.command.handoverOperation === 'accept' ? 'primary' : 'quiet'
                        }
                        disabled={
                          !action.enabled ||
                          (end ? !connected || !!endingRecovery.pending : transferBlocked)
                        }
                        onPress={() => void (end ? endingRecovery.dispatch(action) : send(action))}
                      >
                        {action.command.handoverOperation === 'accept' ? 'Agree' : action.label}
                      </Button>
                      {action.reason && <p className="ol-caption">{action.reason}</p>}
                    </div>
                  );
                })}
                {offer && !trade.giftOnly && (
                  <Button variant="quiet" disabled={blocked} onPress={() => begin(offer)}>
                    Edit offer
                  </Button>
                )}
                {!offer && (
                  <Button variant="quiet" disabled={blocked} onPress={() => begin()}>
                    Start trade
                  </Button>
                )}
              </>
            )}
          </div>
          {paused && (editingDraft || offer?.incoming) && (
            <p className="ol-caption">Resume the world to show items or agree to a trade.</p>
          )}
          {editingDraft && (givesNeedReview || requested.some((row) => row.needsReview)) && (
            <p role="status" className="ol-caption">
              Remove the grayed-out items before agreeing to this trade.
            </p>
          )}
          {editingDraft && giveHeld && (
            <p className="ol-caption">
              Reduce the offered quantity to what’s available for transfer, or show the items.
            </p>
          )}
          {editingDraft &&
            requested.some((row) => !row.needsReview && !requestIsAuthorized(row)) && (
              <p role="status" className="ol-caption">
                You can no longer review a requested item. Remove it or open its current disclosure.
              </p>
            )}
          {stale && !reviewCurrent && <p role="status">{labels.draftChanged}</p>}
          {offer?.constructionUse && !editingDraft && (
            <details>
              <summary>Agreed material use</summary>
              <p>
                {offer.constructionUse.detail.replaceAll(
                  '{minutes}',
                  String(
                    Math.max(0, Math.ceil((offer.constructionUse.terms.expiresAt - simTime) / 60)),
                  ),
                )}
              </p>
              <GameDeadline at={offer.constructionUse.terms.expiresAt} />
            </details>
          )}
          {(inventoryReceipt || inventoryReadBlocked) && !recovery.pending && (
            <p role="status">
              {inventoryReadBlocked
                ? 'The original Inventory request could not be read. Restore browser storage and open Inventory to recover it before trading again.'
                : 'An Inventory trade request needs its original receipt checked. Open Inventory and check the original result before trading again.'}
            </p>
          )}
          {/* The shared command/receipt area owns its result; keep independent local feedback. */}
          {message && message !== recovery.message && <p role="status">{message}</p>}
          <TradeCommandStatus recovery={recovery} connected={connected} />
          <TradeCommandStatus recovery={endingRecovery} connected={connected} />
          {uncertain && (
            <Button variant="quiet" disabled={!connected || pending} onPress={refreshDraft}>
              {labels.review}
            </Button>
          )}
          <section
            className="ol-trade-conversation"
            aria-label={`Conversation with ${trade.personName}`}
          >
            <h4 className="ol-eyebrow">Conversation</h4>
            <ConversationThread
              conversationKey={JSON.stringify([privateOwner, trade.personId])}
              items={speech.map((line) => ({
                id: line.id,
                content: (
                  <p
                    className="ol-trade-speech"
                    data-own={line.speakerId === view.player.id || undefined}
                  >
                    <strong>{line.speaker}</strong> <span>{line.text}</span>{' '}
                    <EventTime time={line.time} format="clock" />
                  </p>
                ),
              }))}
              visible={visible && connected}
              ariaLabel={`Perceived speech with ${trade.personName}`}
              preserveReading
              liveAnnouncements="off"
            />
            <div ref={negotiation} className="ol-trade-negotiation-input" />
          </section>
        </div>
      </div>
    </section>
  );
}

/** Paging changes the available rows, never the exact selected disclosure. A
 * private evidence-epoch change remounts this reader before old bodies can render. */
function TradeDisclosurePicker({
  trade,
  visible,
  connected,
  disabled,
  add,
  onRead,
}: {
  trade: ItemTradeView;
  visible: boolean;
  connected: boolean;
  disabled: boolean;
  add(lot: TradeLotView): void;
  onRead(lots: TradeLotView[]): void;
}) {
  const id = useId();
  const [query, setQuery] = useState('');
  const [choice, setChoice] = useState<TradeLotView>();
  const [page, setPage] = useState<{ context: string; cursor?: string }>();
  const [refresh, setRefresh] = useState(0);
  const [read, setRead] = useState<{ key: string; value?: TradeDisclosuresPage; error?: string }>();
  const context = JSON.stringify([trade.personId, trade.knownLots, query]);
  const cursor = page?.context === context ? page.cursor : undefined;
  const key = JSON.stringify([context, cursor, refresh]);
  const available = visible && connected;
  const current = useRef<string | null>(null);
  const readChoices = useRef(onRead);
  readChoices.current = onRead;
  current.current = available ? key : null;
  useEffect(() => {
    if (!available) return;
    const abort = new AbortController();
    const timer = setTimeout(
      () => {
        void postContactRead<TradeDisclosuresPage>(
          '/api/trade/disclosures',
          {
            personId: trade.personId,
            query,
            ...(cursor ? { cursor } : {}),
          },
          [trade.personId],
          abort.signal,
        )
          .then((result) => {
            if (abort.signal.aborted || current.current !== key) return;
            if (!result.ok)
              throw new Error(result.message ?? 'Remembered trade items are unavailable.');
            setRead({ key, value: result });
            readChoices.current(result.items);
          })
          .catch((error) => {
            if (!abort.signal.aborted && current.current === key)
              setRead({ key, error: error instanceof Error ? error.message : String(error) });
          });
      },
      query ? 150 : 0,
    );
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [key, available]);
  const result = read?.key === key ? read : undefined;
  const rows = result?.value?.items ?? [];
  const currentChoice = choice && (rows.find((lot) => lot.id === choice.id) ?? choice);
  const options = currentChoice && !rows.includes(currentChoice) ? [currentChoice, ...rows] : rows;
  const loading = available && !result;
  return (
    <div className="ol-trade-request">
      <label htmlFor={id + '-query'}>Search remembered items</label>
      <input
        id={id + '-query'}
        type="search"
        value={query}
        maxLength={160}
        disabled={disabled}
        onChange={(event) => {
          setQuery(event.target.value);
          setPage(undefined);
        }}
      />
      <label htmlFor={id + '-choice'}>{trade.labels.receive}</label>
      <select
        id={id + '-choice'}
        value={currentChoice?.id ?? ''}
        disabled={disabled}
        onChange={(event) => setChoice(options.find((lot) => lot.id === event.target.value))}
      >
        <option value="">{trade.labels.choose}</option>
        {options.map((lot) => (
          <option key={lot.id} value={lot.id}>
            {lot.label}
          </option>
        ))}
      </select>
      <Button
        size="sm"
        variant="quiet"
        disabled={disabled || !currentChoice}
        onPress={() => currentChoice && add(currentChoice)}
      >
        Add requested item
      </Button>
      <LoadingIndicator active={loading} label="Reading remembered trade items" />
      {result?.error && <p role="alert">{result.error}</p>}
      {result?.value && !rows.length && (
        <p role="status">
          {result.value.next
            ? 'No match in this part of your remembered items. More remain to search.'
            : query
              ? 'No remembered items match this search.'
              : 'No item disclosures are remembered here.'}
        </p>
      )}
      <div className="ol-actions">
        {result?.value?.next && (
          <Button
            size="sm"
            variant="quiet"
            disabled={disabled || loading}
            onPress={() => setPage({ context, cursor: result.value!.next })}
          >
            Next remembered items
          </Button>
        )}
        {cursor && (
          <Button
            size="sm"
            variant="quiet"
            disabled={disabled || loading}
            onPress={() => setPage(undefined)}
          >
            First remembered items
          </Button>
        )}
        <Button
          size="sm"
          variant="quiet"
          disabled={!available || loading}
          onPress={() => {
            setPage(undefined);
            setRefresh((value) => value + 1);
          }}
        >
          Refresh remembered items
        </Button>
      </div>
      <p className="ol-caption">{trade.labels.remembered}</p>
    </div>
  );
}

/** The original receipt remains reachable even if its trade partner leaves sight. */
export function TradeCommandStatus({
  recovery,
  connected,
}: {
  recovery: InventoryCommandRecovery;
  connected: boolean;
}) {
  if (!recovery.pending && !recovery.message) return null;
  return (
    <section className="ol-trade-command-result" aria-label="Trade result">
      {recovery.pending && (
        <>
          <p role="status">
            {recovery.pending.status === 'sending'
              ? 'Sending this trade request…'
              : recovery.pending.status === 'checking'
                ? 'Checking the original trade result…'
                : recovery.pending.accepted
                  ? 'Waiting for the save.'
                  : 'Check the original result before trading again.'}
          </p>
          <Button
            variant="quiet"
            disabled={!connected || recovery.pending.status !== 'unknown'}
            onPress={() => void recovery.check()}
          >
            {recovery.pending.accepted
              ? 'Check save'
              : recovery.pending.request
                ? 'Check original trade result'
                : 'Read retained trade request'}
          </Button>
        </>
      )}
      {recovery.message && <p role="status">{recovery.message}</p>}
    </section>
  );
}

/** An exact ending can use the viewer's remembered terms without a live contact. */
export function RememberedTradeOffers({
  view,
  recovery,
  connected,
}: {
  view: GameView;
  recovery: InventoryCommandOperations;
  connected: boolean;
}) {
  const offers = view.player.itemOffers ?? [];
  if (!offers.length && !recovery.pending && !recovery.message) return null;
  return (
    <details className="ol-plan-card">
      <summary>Trade offers</summary>
      {offers.map((offer, index) => {
        const label = offer.incoming ? 'Decline' : 'Withdraw';
        const enabled = connected && !!view.access?.controlling && !recovery.pending;
        return (
          <article className="ol-plan-card" key={offer.id}>
            <strong>
              {offer.incoming ? 'Offer to you' : 'Your offer'}
              {offers.length > 1 ? ` ${index + 1}` : ''}
            </strong>
            {!!offer.give.length && <p>You give {offer.give.join(', ')}</p>}
            {!!offer.receive.length && <p>You receive {offer.receive.join(', ')}</p>}
            <GameDeadline at={offer.expiresAt} />
            <Button
              size="sm"
              variant="quiet"
              disabled={!enabled}
              onPress={() =>
                void recovery.dispatch({
                  id: 'remembered-offer-' + offer.id,
                  label,
                  enabled,
                  command: offer.command,
                })
              }
            >
              {label}
            </Button>
          </article>
        );
      })}
      <TradeCommandStatus recovery={recovery} connected={connected} />
    </details>
  );
}
