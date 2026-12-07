import { AccessError, postPrivateRead } from '../api';
import { rememberPendingRequest, forgetPendingRequest } from '../pending-requests';
import { useAutomaticReconciliation } from './use-automatic-reconciliation';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { ActionOption, ApiResult, CommandReceiptResult } from '@open-legend/protocol';
import {
  retainTradeInventoryReceipt,
  prepareTradeInventoryReceiptResolution,
  refreshTradeInventoryRecovery,
} from '../trade-drafts';
import type { CommandDispatcher, CommandRequestIdentity } from '../command-request';
import {
  inventoryCommandKey,
  readInventoryCommand as restore,
  type PendingCommand,
} from '../inventory-command-record';

type PendingState = {
  request: PendingCommand;
  status: 'sending' | 'unknown' | 'checking';
  accepted?: boolean;
};
/** Keep uncertain gameplay commands across permitted reconnects. A missing receipt
 * cannot prove that the earlier action did not happen or justify repeating it. */
export function useInventoryCommand({
  worldId,
  actorId,
  timeline,
  scope,
  recoveryScope,
  epoch,
  connected,
  task,
  command,
  onResolved,
}: {
  worldId: string;
  actorId: string;
  timeline?: string;
  scope: string;
  recoveryScope?: string;
  epoch?: string;
  connected: boolean;
  task?:
    | 'construction'
    | 'hearth'
    | 'work-batch'
    | 'attack'
    | 'trade'
    | 'plans'
    | 'stop'
    | 'trade-ending';
  command: CommandDispatcher;
  onResolved?(result: ApiResult, request: PendingCommand): void;
}) {
  const requestKey = inventoryCommandKey(recoveryScope, worldId, actorId, timeline, task);
  const taskName =
    task === 'work-batch'
      ? 'selected work'
      : task === 'trade-ending'
        ? 'offer ending'
        : (task ?? 'inventory');
  const waitForSave = (request: PendingCommand) =>
    task === 'plans' || task === 'trade' || task === 'trade-ending' || !!request.tradeScope;
  const [pending, setPending] = useState<PendingState | undefined>(() =>
    requestKey ? restore(requestKey) : undefined,
  );
  const messageOwner = JSON.stringify([requestKey, scope]);
  const [messageState, setMessageState] = useState({ owner: messageOwner, text: '' });
  const message = messageState.owner === messageOwner ? messageState.text : '';
  // Public command results can still name private possessions. An old async
  // callback cannot show them after the permitted character/scope changes.
  const setMessage = (text: string) => setMessageState({ owner: messageOwner, text });
  const guard = useRef(!!pending);
  const activeCommandId = useRef(pending?.request?.commandId);
  const pendingRef = useRef(pending);
  pendingRef.current = pending;
  const access = JSON.stringify([requestKey, scope, connected]);
  const currentAccess = useRef(access);
  currentAccess.current = access;
  const previousAccess = useRef({ access, requestKey });
  const attempt = useRef(0);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  useLayoutEffect(() => {
    if (previousAccess.current.access === access) return;
    attempt.current++;
    // A renewed connection may check the original receipt without waiting for a
    // request on the abandoned connection. Retention still blocks a new command.
    const retained = requestKey ? restore(requestKey) : undefined;
    const original =
      retained ??
      (previousAccess.current.requestKey === requestKey ? pendingRef.current : undefined);
    previousAccess.current = { access, requestKey };
    guard.current = !!original;
    activeCommandId.current = original?.request?.commandId;
    setPending(original ? { ...original, status: 'unknown' } : undefined);
  }, [access, requestKey]);

  useLayoutEffect(() => {
    if (requestKey) refreshTradeInventoryRecovery(requestKey);
    const request = pending?.request;
    if (request?.tradeScope) retainTradeInventoryReceipt(request.tradeScope, request.commandId);
  }, [requestKey]);

  function isCurrent(ticket: number, commandId: string) {
    return (
      alive.current &&
      currentAccess.current === access &&
      attempt.current === ticket &&
      activeCommandId.current === commandId
    );
  }

  function finish(result: ApiResult, request: PendingCommand, ticket: number, recovered = false) {
    const { commandId, tradeScope } = request;
    if (!requestKey || !isCurrent(ticket, commandId)) return;
    // A response from a former component can arrive after reconnect recovered that
    // command and the current component started another one. It cannot erase the latter.
    const releaseTrade = tradeScope
      ? prepareTradeInventoryReceiptResolution(request, result, recovered)
      : undefined;
    forgetPendingRequest(requestKey, request);
    releaseTrade?.();
    refreshTradeInventoryRecovery(requestKey);
    activeCommandId.current = undefined;
    guard.current = false;
    if (alive.current) {
      setPending(undefined);
      setMessage(result.message);
      onResolved?.(result, request);
    }
  }

  async function dispatch(
    action: ActionOption,
    tradeScope?: string,
    identity?: CommandRequestIdentity,
  ): Promise<ApiResult> {
    if (
      guard.current ||
      (identity !== undefined && identity.commandEpoch !== epoch) ||
      !connected ||
      !epoch ||
      !action.enabled ||
      currentAccess.current !== access
    )
      return {
        ok: false,
        code: guard.current ? 'unconfirmed' : 'unavailable',
        message: guard.current
          ? `Waiting for the previous ${taskName} action to finish.`
          : 'Reconnect with current character control before acting. Nothing was sent.',
      };
    if (!requestKey) {
      const message = `Refresh character access before ${task ? 'starting this work' : 'changing possessions'}.`;
      setMessage(message);
      return {
        ok: false,
        code: 'unavailable',
        message: `${message} Nothing was sent.`,
      };
    }
    const previous = restore(requestKey);
    if (previous) {
      guard.current = true;
      activeCommandId.current = previous.request?.commandId;
      setPending(previous);
      refreshTradeInventoryRecovery(requestKey);
      setMessage(`The previous ${taskName} action is still being confirmed.`);
      return {
        ok: false,
        code: 'unconfirmed',
        message: `The previous ${taskName} action is still being confirmed. Nothing was sent.`,
      };
    }
    guard.current = true;
    const request: PendingCommand = {
      commandId: identity?.commandId ?? crypto.randomUUID(),
      commandEpoch: identity?.commandEpoch ?? epoch,
      command: action.command,
      label: action.label,
      ...(tradeScope ? { tradeScope } : {}),
    };
    rememberPendingRequest(requestKey, request);
    if (tradeScope) retainTradeInventoryReceipt(tradeScope, request.commandId);
    activeCommandId.current = request.commandId;
    const ticket = ++attempt.current;
    setPending({ request, status: 'sending' });
    setMessage('');
    let outcome: ApiResult = {
      ok: false,
      code: 'unconfirmed',
      message: 'The outcome is not confirmed yet. Reconnecting will refresh it automatically.',
    };
    try {
      const result = await command(action, request);
      if (!isCurrent(ticket, request.commandId)) return outcome;
      if (waitForSave(request) && result.ok) {
        setPending({ request, status: 'unknown', accepted: true });
        setMessage('Accepted. Waiting for the save.');
        return result;
      }
      if (!['unconfirmed', 'expired', 'idempotency-conflict'].includes(result.code)) {
        finish(result, request, ticket);
        return result;
      }
      outcome = result;
      setMessage(result.message);
    } catch (error: unknown) {
      if (!isCurrent(ticket, request.commandId)) return outcome;
      refreshTradeInventoryRecovery(requestKey);
      const message = error instanceof Error ? error.message : 'The outcome is unknown.';
      outcome = {
        ok: false,
        code: 'unconfirmed',
        message,
      };
      setMessage(message);
    }
    if (isCurrent(ticket, request.commandId)) setPending({ request, status: 'unknown' });
    return outcome;
  }

  async function check(signal?: AbortSignal) {
    if (!connected || pending?.status !== 'unknown' || currentAccess.current !== access) return;
    const ticket = ++attempt.current;
    const request = pending.request;
    setPending({ request, status: 'checking', accepted: pending.accepted });
    try {
      const receipt = await postPrivateRead<CommandReceiptResult>(
        '/api/command/receipt',
        {
          commandId: request.commandId,
          commandEpoch: request.commandEpoch,
          command: request.command,
        },
        signal,
      );
      if (!isCurrent(ticket, request.commandId)) return;
      if (receipt.scope !== scope) {
        setMessage('Character access changed. Reconnecting will refresh the result.');
      } else if (receipt.status === 'resolved') {
        if (waitForSave(request) && receipt.result.ok && receipt.saveStatus !== 'saved') {
          setPending({ request, status: 'unknown', accepted: true });
          setMessage('Accepted. Waiting for the save.');
          return;
        }
        finish(receipt.result, request, ticket, true);
        return;
      } else if (receipt.status === 'expired') {
        // The host closed the original request window. Release only this
        // request's guard, preserving the draft and the unknown outcome.
        finish({ ok: false, code: 'expired', message: receipt.message }, request, ticket, true);
        return;
      } else {
        setMessage(receipt.message);
        if (receipt.status === 'unavailable') {
          setPending({ request, status: 'unknown', accepted: pending.accepted });
          return false;
        }
      }
    } catch (error: unknown) {
      if (error instanceof AccessError) {
        if (isCurrent(ticket, request.commandId)) {
          setPending({ request, status: 'unknown', accepted: pending.accepted });
          setMessage(error.message);
        }
        return false;
      }
      if (!isCurrent(ticket, request.commandId)) return;
      if (requestKey) refreshTradeInventoryRecovery(requestKey);
      if (!signal?.aborted)
        setMessage(error instanceof Error ? error.message : 'The result is still unknown.');
    }
    if (isCurrent(ticket, request.commandId))
      setPending({ request, status: 'unknown', accepted: pending.accepted });
  }

  useAutomaticReconciliation(
    pending?.request && pending.status !== 'sending'
      ? JSON.stringify([access, pending.request.commandId])
      : undefined,
    connected,
    pending?.status !== 'unknown',
    check,
  );

  return { pending, message, dispatch, setMessage };
}

/** Several trade entrances observe one command owner; none owns a second sender. */
export type InventoryCommandOperations = ReturnType<typeof useInventoryCommand>;
export type InventoryCommandRecovery = Pick<InventoryCommandOperations, 'pending' | 'message'>;
