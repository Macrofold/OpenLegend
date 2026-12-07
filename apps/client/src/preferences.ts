import { useCallback, useMemo, useSyncExternalStore, type SetStateAction } from 'react';

type Entry = {
  value: unknown;
  revision: number;
  active: boolean;
  accountOwned: boolean;
  listeners: Set<() => void>;
};
const entries = new Map<string, Entry>();
const dirty = new Map<string, Entry>();
let database: Promise<IDBDatabase | undefined> | undefined;
let timer: ReturnType<typeof setTimeout> | undefined;
let writing = false;

function openDatabase(): Promise<IDBDatabase | undefined> {
  return (database ??= new Promise((resolve) => {
    try {
      const request = indexedDB.open('open-legend-preferences', 1);
      request.onupgradeneeded = () => request.result.createObjectStore('preferences');
      request.onerror = () => resolve(undefined);
      request.onsuccess = () => {
        const db = request.result;
        db.onversionchange = () => db.close();
        resolve(db);
      };
    } catch {
      resolve(undefined);
    }
  }));
}

// A quarter second of quiet coalesces slider/key repeats without delaying the
// visible choice. This is optional persistence, never an input debounce.
function scheduleWrite() {
  clearTimeout(timer);
  timer = setTimeout(() => void flush(), 250);
}
async function flush() {
  timer = undefined;
  if (writing || !dirty.size) return;
  writing = true;
  const db = await openDatabase();
  if (!db) {
    dirty.clear();
    writing = false;
    return;
  }
  const batch = [...dirty].filter(([, entry]) => entry.active);
  for (const [key] of batch) dirty.delete(key);
  if (!batch.length) {
    writing = false;
    return;
  }
  try {
    await new Promise<void>((resolve, reject) => {
      const transaction = db.transaction('preferences', 'readwrite');
      const store = transaction.objectStore('preferences');
      for (const [key, entry] of batch) store.put(entry.value, key);
      transaction.oncomplete = () => resolve();
      transaction.onabort = () => reject(transaction.error);
      transaction.onerror = () => reject(transaction.error);
    });
  } catch {
    // Losing the latest optional snapshot never rolls back the live preference.
  } finally {
    writing = false;
    if (dirty.size) scheduleWrite();
  }
}

/** One immediate in-memory value and one asynchronous initial read per key. A
 * user change wins over a late read. Writes retain only the latest dirty value,
 * share one IndexedDB transaction, and never block input or shutdown. Only
 * existing device preferences belong here: no private drafts or request bodies.
 * The caller owns subscription cleanup; account-owned keys include that scope.
 * docs/projects/gameplay-io-isolation-tech-design.md#player-views-and-local-snapshots */
export function preference<T>(
  key: string,
  fallback: T,
  valid: (value: unknown) => value is T,
  accountOwned = false,
) {
  let entry = entries.get(key);
  if (!entry) {
    entry = { value: fallback, revision: 0, active: true, accountOwned, listeners: new Set() };
    entries.set(key, entry);
    const original = entry;
    void openDatabase().then((db) => {
      if (!db || !original.active || original.revision) return;
      try {
        const request = db
          .transaction('preferences', 'readonly')
          .objectStore('preferences')
          .get(key);
        request.onsuccess = () => {
          if (!original.active || original.revision || !valid(request.result)) return;
          original.value = request.result;
          for (const listener of original.listeners) listener();
        };
        request.onerror = () => {};
      } catch {
        // Keep the existing default when this optional read is unavailable.
      }
    });
  }
  const owned = entry;
  return {
    get: () => owned.value as T,
    subscribe(listener: () => void) {
      owned.listeners.add(listener);
      return () => {
        owned.listeners.delete(listener);
      };
    },
    set(next: SetStateAction<T>) {
      if (!owned.active) return;
      const value = typeof next === 'function' ? (next as (value: T) => T)(owned.value as T) : next;
      const firstChoice = owned.revision++ === 0;
      const changed = !Object.is(owned.value, value);
      if (!changed && !firstChoice) return;
      owned.value = value;
      dirty.set(key, owned);
      if (changed) for (const listener of owned.listeners) listener();
      scheduleWrite();
    },
  };
}

/** Existing account namespaces stay in IndexedDB; revoke in-page handles and
 * pending writes so another account can never adopt a late read/completion. */
export function releaseAccountPreferences(): void {
  for (const [key, entry] of entries)
    if (entry.accountOwned) {
      entry.active = false;
      entries.delete(key);
      dirty.delete(key);
    }
}

export function usePreference<T>(
  key: string,
  fallback: T,
  valid: (value: unknown) => value is T,
  accountOwned = false,
) {
  const owner = useMemo(() => preference(key, fallback, valid, accountOwned), [key]);
  const value = useSyncExternalStore(owner.subscribe, owner.get);
  const update = useCallback((next: SetStateAction<T>) => owner.set(next), [owner]);
  return [value, update] as const;
}
