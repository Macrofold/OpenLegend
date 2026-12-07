import { pendingRequest } from './pending-requests';
import type { CommandRequestIdentity } from './command-request';

export type PendingCommand = CommandRequestIdentity & {
  command: unknown;
  label: string;
  tradeScope?: string;
};

export function inventoryCommandKey(
  recoveryScope: string | undefined,
  worldId: string,
  actorId: string,
  timeline?: string,
  task?:
    | 'construction'
    | 'hearth'
    | 'work-batch'
    | 'attack'
    | 'trade'
    | 'plans'
    | 'stop'
    | 'trade-ending',
) {
  return recoveryScope
    ? `open-legend:inventory-command:${JSON.stringify([recoveryScope, worldId, actorId, timeline, ...(task ? [task] : [])])}`
    : undefined;
}

/** The session owns this exact request across panel remounts. No storage read. */
export function readInventoryCommand(
  key: string,
): { request: PendingCommand; status: 'unknown' } | undefined {
  const request = pendingRequest<PendingCommand>(key);
  return request ? { status: 'unknown', request } : undefined;
}
