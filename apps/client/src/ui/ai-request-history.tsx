import { useEffect, useMemo, useRef, useState } from 'react';
import type { AiJobPage, AiJobView } from '@open-legend/protocol';
import { AccessError, getScoped } from '../api';
import { Button, Section, Tag } from '../design-system/components';
import { LoadingIndicator } from '../design-system/loading';

type Cursor = NonNullable<AiJobPage['next']>;
const active = ({ status }: AiJobView) =>
  status === 'queued' || status === 'judging' || status === 'generating';
const kind: Record<AiJobView['kind'], string> = {
  chat: 'Reply',
  invention: 'Invention',
  thought: 'Thought',
  action: 'Action',
};
const status: Record<AiJobView['status'], string> = {
  queued: 'Queued',
  judging: 'Checking',
  generating: 'Working',
  completed: 'Completed',
  failed: 'Failed',
  cancelled: 'Cancelled',
  stale: 'Out of date',
};

/** Independent scoped pages discover older active work after restart. The stream
 * summary only invalidates this visible reader; missing entries prove no outcome.
 * One page/read and one due timer are owned here, with no mutation or replay. */
export function AiRequestHistory({
  scope,
  summary,
  connected,
  visible,
}: {
  scope?: string;
  summary: AiJobView[] | null;
  connected: boolean;
  visible: boolean;
}) {
  const [onlyActive, setOnlyActive] = useState(true);
  const [cursors, setCursors] = useState<Array<Cursor | undefined>>([undefined]);
  const [pageIndex, setPageIndex] = useState(0);
  const [read, setRead] = useState<{
    key: string;
    page?: AiJobPage;
    error?: string;
    busy: boolean;
  }>();
  const cursor = cursors[pageIndex];
  const key = JSON.stringify([scope, onlyActive, cursor]);
  const changed = useMemo(
    () => JSON.stringify(summary?.map((job) => [job.id, job.status, job.message])),
    [summary],
  );
  const lastChange = useRef(changed);
  const refreshCurrent = useRef<() => void>(() => {});
  const enabled = visible && connected && !!scope;
  useEffect(() => {
    if (!enabled || !scope) return;
    let stopped = false;
    let blocked = false;
    let activeRead: AbortController | undefined;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let again = false;
    let delay = 1500;
    let observed = '';
    const schedule = (wait: number) => {
      if (!stopped && !blocked && document.visibilityState !== 'hidden')
        timer = setTimeout(load, wait);
    };
    async function load() {
      clearTimeout(timer);
      if (stopped || blocked || document.visibilityState === 'hidden') return;
      if (activeRead) {
        again = true;
        return;
      }
      again = false;
      const controller = new AbortController();
      activeRead = controller;
      let hasActive = false;
      setRead((previous) => ({ ...(previous?.key === key ? previous : {}), key, busy: true }));
      try {
        const query = new URLSearchParams();
        if (onlyActive) query.set('active', '1');
        if (cursor) {
          query.set('beforeCreatedAt', String(cursor.createdAt));
          query.set('beforeId', cursor.id);
        }
        const page = await getScoped<AiJobPage>(`/api/ai/jobs?${query}`, controller.signal);
        if (stopped || controller.signal.aborted) return;
        if (page.scope !== scope)
          throw new AccessError('Request access changed. Reconnect to refresh requests.');
        const signature = JSON.stringify(page.jobs);
        if (signature !== observed) delay = 1500;
        observed = signature;
        hasActive = page.jobs.some(active);
        setRead({ key, page, busy: false });
      } catch (failure) {
        if (stopped || controller.signal.aborted) return;
        blocked = failure instanceof AccessError;
        hasActive = !blocked;
        // A transient refresh failure retains this same-owner, read-only page.
        // Access loss or a changed disclosure key cannot retain its private details.
        setRead((previous) => ({
          ...(!blocked && previous?.key === key ? previous : {}),
          key,
          busy: false,
          error: failure instanceof Error ? failure.message : 'Requests are unavailable.',
        }));
      } finally {
        activeRead = undefined;
        if (stopped) return;
        if (controller.signal.aborted) {
          schedule(0);
          return;
        }
        if (again) {
          again = false;
          schedule(0);
        } else if (hasActive) {
          schedule(delay);
          delay = Math.min(delay * 2, 30_000);
        }
      }
    }
    const wake = () => {
      clearTimeout(timer);
      delay = 1500;
      if (document.visibilityState === 'hidden') activeRead?.abort();
      else if (!activeRead) void load();
      else again = true;
    };
    refreshCurrent.current = () => {
      delay = 1500;
      void load();
    };
    lastChange.current = changed;
    document.addEventListener('visibilitychange', wake);
    void load();
    return () => {
      stopped = true;
      clearTimeout(timer);
      activeRead?.abort();
      refreshCurrent.current = () => {};
      document.removeEventListener('visibilitychange', wake);
    };
  }, [key, enabled]);
  useEffect(() => {
    if (changed === undefined || lastChange.current === changed) return;
    lastChange.current = changed;
    refreshCurrent.current();
  }, [changed]);
  const current = read?.key === key ? read : undefined;
  function choose(activeOnly: boolean) {
    setOnlyActive(activeOnly);
    setCursors([undefined]);
    setPageIndex(0);
  }
  return (
    <Section title="Requests">
      <div className="ol-operations-row">
        <Button size="sm" variant="quiet" aria-pressed={onlyActive} onPress={() => choose(true)}>
          Active
        </Button>
        <Button size="sm" variant="quiet" aria-pressed={!onlyActive} onPress={() => choose(false)}>
          Recent
        </Button>
      </div>
      <LoadingIndicator active={enabled && !!current?.busy} label="Reading requests" />
      {!connected && <p role="status">Reconnect to refresh requests.</p>}
      {current?.error && <p role="status">{current.error}</p>}
      {current?.page?.jobs.length === 0 && (
        <p>
          {onlyActive ? 'No active requests on this page.' : 'No recent requests on this page.'}
        </p>
      )}
      {current?.page?.jobs.map((job) => (
        <p key={job.id}>
          <Tag>{status[job.status]}</Tag> {kind[job.kind]}: {job.message}
        </p>
      ))}
      <div className="ol-operations-row">
        {pageIndex > 0 && (
          <Button
            size="sm"
            disabled={!enabled || !!current?.busy}
            onPress={() => setPageIndex((value) => value - 1)}
          >
            Newer requests
          </Button>
        )}
        {current?.page?.next && (
          <Button
            size="sm"
            disabled={!enabled || !!current.busy}
            onPress={() => {
              setCursors((previous) => [...previous.slice(0, pageIndex + 1), current.page!.next]);
              setPageIndex((value) => value + 1);
            }}
          >
            More requests
          </Button>
        )}
      </div>
    </Section>
  );
}
