/** Page-lifetime intentions, keyed by the existing private operation scope.
 * No serialization or browser storage: remounts share the original object, while
 * reload starts from server state. Access cleanup owns removal of abandoned scopes.
 * docs/projects/gameplay-io-isolation-tech-design.md#client */
const requests = new Map<string, unknown>();

export function pendingRequest<T>(key: string | undefined): T | undefined {
  return key ? (requests.get(key) as T | undefined) : undefined;
}

export function rememberPendingRequest<T>(key: string, request: T): void {
  if (requests.has(key) && requests.get(key) !== request)
    throw new Error('Waiting for the previous action to finish. Nothing was sent.');
  requests.set(key, request);
}

/** A late completion may release only the exact object admitted by its sender. */
export function forgetPendingRequest<T>(key: string, request: T): void {
  if (requests.get(key) === request) requests.delete(key);
}

export function prunePendingRequests(keep: (key: string) => boolean): void {
  for (const key of requests.keys()) if (!keep(key)) requests.delete(key);
}
