import { SearchInput } from '../design-system/search-input';
import { LoadingIndicator } from '../design-system/loading';
import { useEffect, useRef, useState } from 'react';
import { formatDisplayNumber } from '@open-legend/language';
import type {
  ActionOption,
  ApiResult,
  KnownPlaceInspection,
  KnownPlacesPage,
  KnownPlaceView,
} from '@open-legend/protocol';
import type { WorldPoint } from '@open-legend/spatial';
import { post } from '../api';
import { Button, EmptyState, Icon, IconButton } from '../design-system/components';
import { EventTime } from './event-time';

type Result<T> = T | { ok: false; message?: string };
const reference = (place: KnownPlaceView) => ({
  id: place.id,
  sourceId: place.sourceId,
  revision: place.revision,
});

/** Last-known evidence remains separate from live object inspection and admitted movement. */
export function KnownPlaces({
  revision,
  visible,
  paused,
  focus,
  command,
}: {
  revision: string;
  visible: boolean;
  paused: boolean;
  focus(point: WorldPoint): void;
  command(action: ActionOption): Promise<ApiResult>;
}) {
  const [draft, setDraft] = useState(''),
    [query, setQuery] = useState('');
  const [page, setPage] = useState<KnownPlacesPage>(),
    [entries, setEntries] = useState<KnownPlaceView[]>([]);
  const [inspection, setInspection] = useState<KnownPlaceInspection>();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [message, setMessage] = useState('');
  const [loadedRevision, setLoadedRevision] = useState(revision);
  const [inspecting, setInspecting] = useState(false);
  const newer = loadedRevision !== revision;
  const request = useRef(0),
    detailRequest = useRef(0),
    searchInput = useRef<HTMLInputElement>(null);
  const active = useRef(visible);
  active.current = visible;
  const loadedQuery = useRef<string | undefined>(undefined);
  const currentPage = loadedQuery.current === query;
  const pageAbort = useRef<AbortController | undefined>(undefined);
  const detailAbort = useRef<AbortController | undefined>(undefined);
  const detailHeading = useRef<HTMLHeadingElement>(null);
  const inspectionFocus = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    // A completed inspection must not interrupt a newer search or another task.
    if (visible && inspection && document.activeElement === inspectionFocus.current)
      detailHeading.current?.focus();
  }, [inspection?.place.sourceId]);

  async function load(more = false) {
    if (!active.current || (more && !currentPage)) return;
    pageAbort.current?.abort();
    const abort = new AbortController();
    pageAbort.current = abort;
    const id = ++request.current;
    setBusy(true);
    setError('');
    try {
      const result = await post<Result<KnownPlacesPage>>(
        '/api/known-places',
        {
          query,
          ...(more && page?.next ? { cursor: page.next } : {}),
        },
        abort.signal,
      );
      if (id !== request.current || !active.current) return;
      if (!result.ok) throw new Error(result.message ?? 'Known places are unavailable.');
      if (!more) loadedQuery.current = query;
      setPage(result);
      setEntries((old) => {
        if (!more) return result.entries;
        const incomingIds = new Set(result.entries.map((place) => place.id));
        return [...old.filter((place) => !incomingIds.has(place.id)), ...result.entries];
      });
      // The revision belongs to this read, not to a newer publication received while it waited.
      // Appending does not refresh older pages that remain in the list.
      // docs/ui-ux/react.md#effects-asynchronous-work-and-mutations
      if (!more) setLoadedRevision(revision);
    } catch (failure) {
      if (id === request.current)
        setError(failure instanceof Error ? failure.message : String(failure));
    } finally {
      if (id === request.current) setBusy(false);
    }
  }
  useEffect(() => {
    if (visible) {
      if (loadedQuery.current !== query) {
        setInspection(undefined);
        setInspecting(false);
        setMessage('');
        void load();
      } else if (!page) void load();
    } else {
      setBusy(false);
      setInspecting(false);
      if (!inspection) setMessage('');
    }
    return () => {
      request.current++;
      detailRequest.current++;
      pageAbort.current?.abort();
      detailAbort.current?.abort();
    };
  }, [query, visible]);

  async function inspect(place: KnownPlaceView, refresh = false) {
    if (!active.current) return;
    detailAbort.current?.abort();
    const abort = new AbortController();
    detailAbort.current = abort;
    const id = ++detailRequest.current;
    if (!refresh) {
      inspectionFocus.current?.focus({ preventScroll: true });
      setInspection(undefined);
      setMessage('');
    }
    setError('');
    setInspecting(true);
    try {
      const result = await post<Result<KnownPlaceInspection>>(
        '/api/known-places/inspect',
        reference(place),
        abort.signal,
      );
      if (id !== detailRequest.current || !active.current) return;
      if (!result.ok) {
        setInspection(undefined);
        throw new Error(result.message ?? 'This observation is unavailable.');
      }
      setInspection(result);
      setMessage('');
    } catch (failure) {
      if (id === detailRequest.current) {
        setMessage('');
        setError(failure instanceof Error ? failure.message : String(failure));
        setInspection(
          (old) =>
            old && {
              ...old,
              move: { ...old.move, enabled: false, reason: 'Recheck movement before acting.' },
            },
        );
      }
    } finally {
      if (id === detailRequest.current) setInspecting(false);
    }
  }
  useEffect(() => {
    // Pause changes movement admission, not the remembered place or reading task.
    // Refresh only this meaningful boundary, rather than every world publication.
    if (visible && inspection) void inspect(inspection.place, true);
  }, [paused, visible]);

  async function move(selected: KnownPlaceInspection) {
    if (!active.current) return;
    const id = ++detailRequest.current;
    // The pending button becomes disabled; keep keyboard focus in the remembered
    // place rather than handing its key events back to the world.
    detailHeading.current?.focus({ preventScroll: true });
    setBusy(true);
    setError('');
    try {
      const result = await command(selected.move);
      if (id !== detailRequest.current || !active.current) return;
      setMessage(
        result.ok
          ? 'Movement requested. Your current activity shows progress or a route failure.'
          : result.message,
      );
      if (!result.ok)
        setInspection({
          ...selected,
          move: { ...selected.move, enabled: false, reason: result.message },
        });
    } catch (failure) {
      if (id === detailRequest.current)
        setError(failure instanceof Error ? failure.message : String(failure));
    } finally {
      if (id === detailRequest.current) setBusy(false);
    }
  }

  return (
    <div className="ol-known-places">
      <p className="ol-caption">
        Places you learned about, with their last-known locations. Conditions may have changed.
      </p>
      <form
        className="ol-memory-search"
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          setQuery(draft.trim());
        }}
      >
        <SearchInput
          ref={searchInput}
          aria-label="Search known places"
          placeholder="Search known places…"
          value={draft}
          maxLength={200}
          onChange={(event) => setDraft(event.target.value)}
        >
          {draft && (
            <IconButton
              icon="ui.close"
              label="Clear place search"
              onPress={() => {
                setDraft('');
                setQuery('');
                searchInput.current?.focus();
              }}
            />
          )}
        </SearchInput>
        <Button size="sm" type="submit" isDisabled={busy}>
          Search
        </Button>
      </form>
      <Button
        size="sm"
        variant="quiet"
        isDisabled={busy}
        onPress={() => {
          detailRequest.current++;
          detailAbort.current?.abort();
          setInspecting(false);
          setInspection(undefined);
          setMessage('');
          void load();
        }}
      >
        {newer ? 'New or updated observations — refresh' : 'Refresh known places'}
      </Button>
      <p ref={inspectionFocus} tabIndex={-1} className="ol-meta" role="status">
        {message}
        <LoadingIndicator active={busy || inspecting} label="Reading known places" />
      </p>
      {error && <p role="alert">{error}</p>}
      {error && !currentPage && page && <p>Earlier search results remain below.</p>}
      {!busy && currentPage && page && !entries.length && (
        <EmptyState title={query ? 'No matching known places.' : 'No places learned yet.'}>
          {page.next
            ? 'More remembered places remain to search.'
            : query
              ? 'Try another name or clear the search.'
              : 'Explore and notice a useful place to remember it here.'}
        </EmptyState>
      )}
      <ul
        className="ol-known-place-list"
        aria-label={currentPage ? 'Known places' : 'Previous search results'}
      >
        {entries.map((place) => (
          <li key={place.id}>
            <strong>{place.label}</strong>
            <p className="ol-caption">{place.description}</p>
            <p className="ol-caption">
              {place.reportedBy ? 'Reported location' : 'Last observed location'}:{' '}
              {place.locationLabel}, {formatDisplayNumber(place.position.x)},{' '}
              {formatDisplayNumber(place.position.y)}, {formatDisplayNumber(place.position.z)} m.
              <br />
              {place.reportedBy ? `Report from ${place.reportedBy} about ` : 'Last observed '}
              <EventTime time={place.time} />
            </p>
            {place.corrected && <p className="ol-caption">Observation corrected</p>}
            <Button
              size="sm"
              variant="quiet"
              isDisabled={busy}
              onPress={() => void inspect(place)}
              aria-label={`Inspect ${place.label}`}
            >
              Inspect
            </Button>
          </li>
        ))}
      </ul>
      {currentPage && page?.next && (
        <Button size="sm" variant="quiet" isDisabled={busy} onPress={() => void load(true)}>
          {page.scanLimited ? 'Search more known places' : 'More known places'}
        </Button>
      )}
      {inspection && (
        <section
          className="ol-known-place-detail"
          aria-label={`Remembered place: ${inspection.place.label}`}
        >
          <h3 ref={detailHeading} tabIndex={-1} className="ol-heading">
            {inspection.place.label}
          </h3>
          <p>{inspection.place.description}</p>
          <p className="ol-caption">
            {inspection.place.reportedBy ? 'Reported location' : 'Last observed location'}:{' '}
            {inspection.place.locationLabel}, {formatDisplayNumber(inspection.place.position.x)},{' '}
            {formatDisplayNumber(inspection.place.position.y)},{' '}
            {formatDisplayNumber(inspection.place.position.z)} m.
            <br />
            {inspection.place.reportedBy
              ? `Report from ${inspection.place.reportedBy} about `
              : 'Last observed '}
            <EventTime time={inspection.place.time} />
          </p>
          <Button size="sm" variant="quiet" onPress={() => focus(inspection.place.position)}>
            Focus last-known location
          </Button>
          <p className="ol-caption">
            Focus changes the camera. It leaves your character where they are.
          </p>
          <p>{inspection.moveDescription}</p>
          <Button
            size="sm"
            isDisabled={busy || inspecting || paused || !inspection.move.enabled}
            onPress={() => void move(inspection)}
          >
            {inspection.move.label}
          </Button>
          {inspection.move.reason && <p className="ol-caption">{inspection.move.reason}</p>}
          {!inspection.place.corrected && (
            <DescribePlace
              key={inspection.place.sourceId}
              place={inspection.place}
              disabled={busy || inspecting || paused}
              command={command}
            />
          )}
          <Button
            size="sm"
            variant="quiet"
            isDisabled={busy}
            onPress={() => void inspect(inspection.place)}
          >
            Recheck movement
          </Button>
        </section>
      )}
    </div>
  );
}

function DescribePlace({
  place,
  disabled,
  command,
}: {
  place: KnownPlaceView;
  disabled: boolean;
  command(option: ActionOption): Promise<ApiResult>;
}) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [speaking, setSpeaking] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; message: string }>();
  const editor = useRef<HTMLTextAreaElement>(null);
  const describe = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (open) editor.current?.focus();
  }, [open]);

  async function speak() {
    const input = editor.current;
    const utterance = text.trim();
    if (disabled || speaking || !input || !utterance) return;
    const indent = text.length - text.trimStart().length;
    const start = Math.max(0, input.selectionStart - indent);
    const end = Math.min(utterance.length, input.selectionEnd - indent);
    const span =
      start < end && utterance.slice(start, end).trim()
        ? { start, end }
        : { start: 0, end: utterance.length };
    if (utterance.slice(span.start, span.end).trim().length > 160) {
      setResult({ ok: false, message: 'Select a shorter passage of up to 160 characters.' });
      return;
    }
    setSpeaking(true);
    setResult(undefined);
    try {
      const response = await command({
        id: 'describe-place',
        label: 'Say directions',
        enabled: true,
        command: {
          type: 'say',
          text: utterance,
          knownPlace: reference(place),
          directionsSpan: span,
        },
      });
      setResult({
        ok: response.ok,
        message: response.ok ? 'Directions spoken.' : response.message,
      });
      if (response.ok) {
        setText('');
        setOpen(false);
        requestAnimationFrame(() => describe.current?.focus());
      }
    } catch (failure) {
      setResult({
        ok: false,
        message: failure instanceof Error ? failure.message : 'Directions could not be spoken.',
      });
    } finally {
      setSpeaking(false);
    }
  }

  return (
    <div>
      {!open && (
        <Button
          ref={describe}
          size="sm"
          variant="quiet"
          isDisabled={disabled}
          onPress={() => setOpen(true)}
        >
          Describe this place
        </Button>
      )}
      {open && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void speak();
          }}
        >
          <label>
            Directions to {place.label}
            <textarea
              ref={editor}
              value={text}
              rows={3}
              onChange={(event) => setText(event.target.value)}
            />
          </label>
          <p className="ol-caption">
            Anyone within earshot can hear you. Select the words that identify the place, or use the
            whole message.
          </p>
          <Button size="sm" type="submit" isDisabled={disabled || speaking || !text.trim()}>
            Say directions
          </Button>
          <Button
            size="sm"
            variant="quiet"
            isDisabled={speaking}
            onPress={() => {
              setOpen(false);
              setResult(undefined);
              requestAnimationFrame(() => describe.current?.focus());
            }}
          >
            Cancel
          </Button>
        </form>
      )}
      {result && <p role={result.ok ? 'status' : 'alert'}>{result.message}</p>}
    </div>
  );
}
