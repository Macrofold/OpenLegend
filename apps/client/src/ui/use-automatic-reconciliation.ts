import { useEffect, useRef } from 'react';

/** Observe an unresolved operation, never submit it. One finite read at a time;
 * idle backoff is 1.5/3/6/12/24/30 seconds, reset by reconnect or page visibility.
 * There is no work when settled, disconnected or hidden. The caller fences its
 * result by request/access identity and forwards the signal to its read. */
export function useAutomaticReconciliation(
  identity: string | undefined,
  enabled: boolean,
  busy: boolean,
  reconcile: (signal: AbortSignal) => Promise<void | false>,
): void {
  const latest = useRef({ identity, enabled, busy, reconcile });
  latest.current = { identity, enabled, busy, reconcile };
  useEffect(() => {
    if (!identity || !enabled) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let active: AbortController | undefined;
    let delay = 1500;
    let blocked = false;
    const isCurrent = () =>
      !stopped && latest.current.enabled && latest.current.identity === identity;
    const schedule = (wait: number) => {
      if (isCurrent() && !blocked && document.visibilityState !== 'hidden')
        timer = setTimeout(read, wait);
    };
    async function read() {
      timer = undefined;
      if (!isCurrent() || document.visibilityState === 'hidden' || active) return;
      if (latest.current.busy) return schedule(1500);
      const controller = new AbortController();
      active = controller;
      try {
        blocked = (await latest.current.reconcile(controller.signal)) === false;
      } catch {
        // The operation owner presents failures; observation never becomes a new send.
      } finally {
        active = undefined;
        schedule(delay);
        delay = Math.min(delay * 2, 30_000);
      }
    }
    const visibility = () => {
      clearTimeout(timer);
      timer = undefined;
      delay = 1500;
      if (document.visibilityState === 'hidden') active?.abort();
      else if (!active) schedule(0);
    };
    document.addEventListener('visibilitychange', visibility);
    schedule(0);
    return () => {
      stopped = true;
      clearTimeout(timer);
      active?.abort();
      document.removeEventListener('visibilitychange', visibility);
    };
  }, [identity, enabled]);
}
